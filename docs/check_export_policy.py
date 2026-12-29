"""Offline review of a proposed S3 export writer. No AWS calls or credentials."""
import json
from copy import deepcopy

OBJECTS = "arn:aws:s3:::example-argumate-reports/redacted/*"
FLAGS = ("BlockPublicAcls", "IgnorePublicAcls", "BlockPublicPolicy", "RestrictPublicBuckets")
baseline = {
    "RolePolicy": {"Version": "2012-10-17", "Statement": [
        {"Effect": "Allow", "Action": "s3:*", "Resource": "*"}
    ]},
    "PublicAccessBlockConfiguration": dict.fromkeys(FLAGS, False)
}
revised = {
    "RolePolicy": {"Version": "2012-10-17", "Statement": [
        {"Effect": "Allow", "Action": "s3:PutObject", "Resource": OBJECTS}
    ]},
    "PublicAccessBlockConfiguration": dict.fromkeys(FLAGS, True)
}


def review(config):
    findings = []
    policy = config.get("RolePolicy", {})
    statements = policy.get("Statement", [])
    if policy.get("Version") != "2012-10-17" or not isinstance(statements, list) or len(statements) != 1:
        findings.append("Expected one role statement in the lab format")
    else:
        statement = statements[0]
        if not isinstance(statement, dict) or set(statement) != {"Action", "Resource", "Effect"}:
            findings.append("Unexpected statement format")
        else:
            if statement["Effect"] != "Allow" or statement["Action"] != "s3:PutObject":
                findings.append("Limit the writer to PutObject")
            if statement["Resource"] != OBJECTS:
                findings.append("Restrict objects to the redacted prefix")
    settings = config.get("PublicAccessBlockConfiguration", {})
    if not all(settings.get(key) is True for key in FLAGS):
        findings.append("Enable all four bucket public access blocks")
    return findings


if __name__ == "__main__":
    for name, cfg in (("baseline", baseline), ("revised", revised)):
        print(name, json.dumps(cfg, indent=2), review(cfg))
    assert len(review(baseline)) == 3 and review(revised) == []
    for field, value in (("Action", "s3:DeleteObject"), ("Resource", "*")):
        changed = deepcopy(revised)
        changed["RolePolicy"]["Statement"][0][field] = value
        assert review(changed)
    changed = deepcopy(revised)
    changed["RolePolicy"]["Statement"].append(baseline["RolePolicy"]["Statement"][0])
    assert review(changed)
    for flag in FLAGS:
        changed = deepcopy(revised)
        del changed["PublicAccessBlockConfiguration"][flag]
        assert review(changed)
    print("Rejected all seven deliberate configuration regressions.")
