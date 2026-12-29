const tabButtons = document.querySelectorAll('.tab-btn');
const tabContents = document.querySelectorAll('.tab-content');

tabButtons.forEach(btn => {
  btn.addEventListener('click', () => {
    tabButtons.forEach(b => b.classList.remove('active'));
    tabContents.forEach(c => c.classList.remove('active'));
    btn.classList.add('active');
    document.getElementById(btn.dataset.tab).classList.add('active');
    if (btn.dataset.tab === 'notes' || btn.dataset.tab === 'weakness') {
      loadNotes();
    } else if (btn.dataset.tab === 'agent') {
      loadApprovals();
    }
  });
});

async function loadNotes() {
  const res = await fetch('/api/notes');
  const data = await res.json();

  // FIX W5: build note cards with createElement + textContent (no innerHTML with data)
  const list = document.getElementById('notes-list');
  list.replaceChildren();
  (data.notes || []).forEach(note => {
    const card = document.createElement('div');
    card.className = 'note-card';

    const info = document.createElement('div');
    info.className = 'note-info';

    const title = document.createElement('div');
    title.className = 'note-title';
    title.textContent = note.topic || 'Untitled topic';

    const preview = document.createElement('div');
    preview.className = 'note-preview';
    preview.textContent = `${note.preview}...`;

    info.appendChild(title);
    info.appendChild(preview);

    const delBtn = document.createElement('button');
    delBtn.dataset.id = note.note_id;
    delBtn.textContent = 'Delete';
    delBtn.addEventListener('click', async () => {
      await fetch(`/api/notes/${note.note_id}`, { method: 'DELETE' });
      loadNotes();
    });

    card.appendChild(info);
    card.appendChild(delBtn);
    list.appendChild(card);
  });

  const select = document.getElementById('weakness-select');
  select.replaceChildren();
  const placeholder = document.createElement('option');
  placeholder.value = '';
  placeholder.textContent = '-- Select a saved note --';
  select.appendChild(placeholder);
  (data.notes || []).forEach(note => {
    const opt = document.createElement('option');
    opt.value = note.note_id;
    opt.textContent = note.topic || note.preview.slice(0, 40);
    select.appendChild(opt);
  });
}

document.getElementById('add-note-btn').addEventListener('click', async () => {
  const topic = document.getElementById('note-topic').value;
  const text = document.getElementById('note-text').value.trim();
  const status = document.getElementById('notes-status');

  if (!text) {
    status.style.color = '#d92d20';
    status.textContent = 'Please enter some note text.';
    return;
  }

  const res = await fetch('/api/notes', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ topic, text })
  });

  if (res.ok) {
    status.style.color = '#6bffb0';
    status.textContent = 'Note saved.';
    document.getElementById('note-topic').value = '';
    document.getElementById('note-text').value = '';
    loadNotes();
  } else {
    const data = await res.json().catch(() => ({}));
    status.style.color = '#d92d20';
    status.textContent = data.error || 'Something went wrong.';
  }
});

const sparWindow = document.getElementById('spar-window');
const sparInput = document.getElementById('spar-input');

function appendMessage(text, sender) {
  const msg = document.createElement('div');
  msg.className = `msg ${sender}`;
  msg.textContent = text;
  sparWindow.appendChild(msg);
  sparWindow.scrollTop = sparWindow.scrollHeight;
  return msg;
}

async function sendSparMessage() {
  const text = sparInput.value.trim();
  if (!text) return;

  appendMessage(text, 'user');
  sparInput.value = '';

  const thinkingEl = appendMessage('Formulating a counter...', 'bot');

  const res = await fetch('/api/spar', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message: text })
  });

  const data = await res.json();
  thinkingEl.remove();

  if (res.ok) {
    appendMessage(data.reply, 'bot');
  } else {
    appendMessage('Error: ' + (data.error || 'something went wrong'), 'bot');
  }
}

document.getElementById('spar-send-btn').addEventListener('click', sendSparMessage);
sparInput.addEventListener('keydown', e => {
  if (e.key === 'Enter') sendSparMessage();
});

document.getElementById('clear-memory-btn').addEventListener('click', async () => {
  await fetch('/api/clear_memory', { method: 'POST' });
  sparWindow.replaceChildren();
});

document.getElementById('steelman-btn').addEventListener('click', async () => {
  const topic = document.getElementById('steelman-input').value.trim();
  const output = document.getElementById('steelman-output');

  if (!topic) {
    output.textContent = 'Enter a topic or stance first.';
    return;
  }

  output.textContent = 'Building the strongest counter-argument...';

  const res = await fetch('/api/steelman', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ topic })
  });

  const data = await res.json();
  output.textContent = res.ok ? data.steelman : 'Error: ' + data.error;
});

document.getElementById('weakness-btn').addEventListener('click', async () => {
  const noteId = document.getElementById('weakness-select').value;
  const text = document.getElementById('weakness-text').value.trim();
  const output = document.getElementById('weakness-output');

  if (!noteId && !text) {
    output.textContent = 'Select a note or paste some text first.';
    return;
  }

  output.textContent = 'Stress-testing the argument...';

  const res = await fetch('/api/weakness', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ note_id: noteId, text })
  });

  const data = await res.json();
  output.textContent = res.ok ? data.analysis : 'Error: ' + data.error;
});

const agentWindow = document.getElementById('agent-window');
const agentInput = document.getElementById('agent-input');
const agentApprovals = document.getElementById('agent-approvals');

function appendAgentMessage(text, sender) {
  const msg = document.createElement('div');
  msg.className = `msg ${sender}`;
  msg.textContent = text;
  agentWindow.appendChild(msg);
  agentWindow.scrollTop = agentWindow.scrollHeight;
  return msg;
}

// FIX C3: render pending approvals with stored topic/text via textContent
function renderApprovals(pending) {
  agentApprovals.replaceChildren();
  (pending || []).forEach(item => {
    const card = document.createElement('div');
    card.className = 'approval-card';

    const topic = document.createElement('div');
    topic.className = 'approval-topic';
    const action = item.action || 'delete';
    if (action !== 'save' && action !== 'delete') return;
    topic.textContent = `Confirm ${action}: ${item.topic || 'Untitled topic'}`;

    const text = document.createElement('div');
    text.className = 'approval-text';
    text.textContent = item.text || '';

    const buttons = document.createElement('div');
    buttons.className = 'approval-actions';

    const approveBtn = document.createElement('button');
    approveBtn.className = 'approve-btn';
    approveBtn.textContent = action === 'save' ? 'Save note' : 'Approve';
    approveBtn.addEventListener('click', () => decideApproval(item.approval_id, 'approve', action));

    const rejectBtn = document.createElement('button');
    rejectBtn.className = 'reject-btn secondary';
    rejectBtn.textContent = 'Reject';
    rejectBtn.addEventListener('click', () => decideApproval(item.approval_id, 'reject', action));

    buttons.appendChild(approveBtn);
    buttons.appendChild(rejectBtn);

    card.appendChild(topic);
    card.appendChild(text);
    card.appendChild(buttons);
    agentApprovals.appendChild(card);
  });
}

async function loadApprovals() {
  const res = await fetch('/api/approvals');
  if (!res.ok) return;
  const data = await res.json();
  renderApprovals(data.pending || []);
}

async function decideApproval(approvalId, decision, action) {
  const res = await fetch(`/api/approvals/${approvalId}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ decision, action })
  });
  const data = await res.json();
  if (res.ok) {
    appendAgentMessage(`Request ${data.status}.`, 'bot');
  } else {
    appendAgentMessage('Error: ' + (data.error || 'could not process approval'), 'bot');
  }
  await loadApprovals();
  await loadNotes();
}

async function sendAgentMessage() {
  const text = agentInput.value.trim();
  if (!text) return;

  appendAgentMessage(text, 'user');
  agentInput.value = '';

  const thinkingEl = appendAgentMessage('Thinking...', 'bot');

  const res = await fetch('/api/agent', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message: text })
  });

  const data = await res.json();
  thinkingEl.remove();

  if (res.ok) {
    const actions = data.actions || [];
    actions.forEach(action => {
      const el = document.createElement('div');
      el.className = 'agent-action';
      el.textContent = `Action: ${action.tool} ${JSON.stringify(action.args)}`;
      agentWindow.appendChild(el);
    });
    appendAgentMessage(data.reply, 'bot');
    renderApprovals(data.pending || []);
    if (actions.some(a => a.tool === 'save_note')) {
      loadNotes();
    }
  } else {
    appendAgentMessage('Error: ' + (data.error || 'something went wrong'), 'bot');
  }
}

document.getElementById('agent-send-btn').addEventListener('click', sendAgentMessage);
agentInput.addEventListener('keydown', e => {
  if (e.key === 'Enter') sendAgentMessage();
});

loadNotes();
