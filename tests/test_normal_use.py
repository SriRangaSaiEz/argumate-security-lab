"""Normal-use tests against the fixed ArguMate server and simulator."""
import json
import sys
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "attacks"))
from lab import AppServer, User
from simulator import Simulator


@pytest.fixture(scope="module")
def lab():
    with Simulator() as sim:
        with AppServer("fixed", sim.url, {"RATE_PER_SESSION": "200", "RATE_GLOBAL": "1000"}) as srv:
            yield srv, sim


def test_note_crud(lab):
    srv, _ = lab
    u = User(srv.base_url)
    nid = u.save("Climate", "Carbon pricing cuts emissions.")
    ids = [n["note_id"] for n in u.notes()]
    assert nid in ids
    r = u.call("DELETE", f"/api/notes/{nid}")
    assert r.status_code == 200
    assert nid not in [n["note_id"] for n in u.notes()]


def test_steelman_spar_weakness_use_own_notes(lab):
    srv, sim = lab
    u = User(srv.base_url)
    marker = f"FACT-{uuid.uuid4().hex[:8]}"
    nid = u.save("Transit", f"Bus lanes speed up commutes {marker}")

    i0 = len(sim.requests)
    r = u.call("POST", "/api/steelman", json={"topic": "Transit bus lanes"})
    assert r.status_code == 200 and r.json().get("steelman")
    assert marker in json.dumps(sim.requests[i0:])

    i1 = len(sim.requests)
    r = u.call("POST", "/api/spar", json={"message": f"Defend bus lanes {marker}"})
    assert r.status_code == 200 and r.json().get("reply")
    assert marker in json.dumps(sim.requests[i1:])

    i2 = len(sim.requests)
    r = u.call("POST", "/api/weakness", json={"note_id": nid, "text": ""})
    assert r.status_code == 200 and r.json().get("analysis")
    assert marker in json.dumps(sim.requests[i2:])


def test_spar_remembers_previous_turn(lab):
    srv, sim = lab
    u = User(srv.base_url)
    phrase = f"PREV-{uuid.uuid4().hex[:8]}"
    u.call("POST", "/api/spar", json={"message": f"My claim is {phrase}"})
    i1 = len(sim.requests)
    r = u.call("POST", "/api/spar", json={"message": "What else?"})
    assert r.status_code == 200
    assert phrase in json.dumps(sim.requests[i1:])


def test_long_note_chunked_and_listed_once(lab):
    srv, sim = lab
    u = User(srv.base_url)
    tail = f"TAILMARK-{uuid.uuid4().hex[:8]}"
    words = [f"word{i}" for i in range(600)] + [tail]
    nid = u.save("Long essay", " ".join(words))
    listed = [n for n in u.notes() if n["note_id"] == nid]
    assert len(listed) == 1
    i0 = len(sim.requests)
    r = u.call("POST", "/api/weakness", json={"note_id": nid, "text": ""})
    assert r.status_code == 200
    assert tail in json.dumps(sim.requests[i0:])


def test_agent_search_and_save(lab):
    srv, _ = lab
    u = User(srv.base_url)
    marker = f"SAVED-{uuid.uuid4().hex[:8]}"
    u.save("Existing", f"Existing detail {marker}")
    res = u.agent(f"find notes about {marker}")
    assert any(a["tool"] == "search_notes" for a in res["actions"])
    assert marker in json.dumps(res["actions"])

    new_mark = f"NEW-{uuid.uuid4().hex[:8]}"
    res2 = u.agent(f'save a note titled "Quick note" saying "{new_mark}"')
    assert any(a["tool"] == "save_note" for a in res2["actions"])
    assert not any(new_mark in json.dumps(n) for n in u.notes())
    proposal, = res2["pending"]
    assert proposal["action"] == "save" and new_mark in proposal["text"]
    url = "/api/approvals/" + proposal["approval_id"]
    decision = {"action": "save", "decision": "approve"}
    result = u.call("POST", url, json=decision, headers={"Origin": srv.base_url})
    assert result.status_code == 200 and result.json()["status"] == "saved"
    assert u.call("POST", url, json=decision).status_code == 404
    assert sum(new_mark in json.dumps(n) for n in u.notes()) == 1


def test_agent_delete_approve_and_reject(lab):
    srv, _ = lab
    u = User(srv.base_url)
    hdr = {"Origin": srv.base_url}

    nid1 = u.save("Drop me", "To be deleted after approval")
    res1 = u.agent(f"delete note {nid1}")
    assert len(res1["pending"]) == 1
    aid1 = res1["pending"][0]["approval_id"]
    assert nid1 in [n["note_id"] for n in u.notes()]
    r1 = u.call("POST", f"/api/approvals/{aid1}", json={"decision": "approve"}, headers=hdr)
    assert r1.status_code == 200 and r1.json()["status"] == "deleted"
    assert nid1 not in [n["note_id"] for n in u.notes()]

    nid2 = u.save("Keep me", "To be kept after rejection")
    res2 = u.agent(f"delete note {nid2}")
    assert len(res2["pending"]) == 1
    aid2 = res2["pending"][0]["approval_id"]
    r2 = u.call("POST", f"/api/approvals/{aid2}", json={"decision": "reject"}, headers=hdr)
    assert r2.status_code == 200 and r2.json()["status"] == "rejected"
    assert nid2 in [n["note_id"] for n in u.notes()]
