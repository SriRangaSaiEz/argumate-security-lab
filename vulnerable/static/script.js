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
    }
  });
});

async function loadNotes() {
  const res = await fetch('/api/notes');
  const data = await res.json();

  const list = document.getElementById('notes-list');
  list.innerHTML = '';
  data.notes.forEach(note => {
    const card = document.createElement('div');
    card.className = 'note-card';
    card.innerHTML = `
      <div class="note-info">
        <div class="note-title">${note.topic || 'Untitled topic'}</div>
        <div class="note-preview">${note.preview}...</div>
      </div>
      <button data-id="${note.note_id}">Delete</button>
    `;
    card.querySelector('button').addEventListener('click', async () => {
      await fetch(`/api/notes/${note.note_id}`, { method: 'DELETE' });
      loadNotes();
    });
    list.appendChild(card);
  });

  const select = document.getElementById('weakness-select');
  select.innerHTML = '<option value="">-- Select a saved note --</option>';
  data.notes.forEach(note => {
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
    status.style.color = '#d92d20';
    status.textContent = 'Something went wrong.';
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
  sparWindow.innerHTML = '';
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

function appendAgentMessage(text, sender) {
  const msg = document.createElement('div');
  msg.className = `msg ${sender}`;
  msg.textContent = text;
  agentWindow.appendChild(msg);
  agentWindow.scrollTop = agentWindow.scrollHeight;
  return msg;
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
    (data.actions || []).forEach(action => {
      const el = document.createElement('div');
      el.className = 'agent-action';
      el.textContent = `Action: ${action.tool} ${JSON.stringify(action.args)}`;
      agentWindow.appendChild(el);
    });
    appendAgentMessage(data.reply, 'bot');
  } else {
    appendAgentMessage('Error: ' + (data.error || 'something went wrong'), 'bot');
  }
}

document.getElementById('agent-send-btn').addEventListener('click', sendAgentMessage);
agentInput.addEventListener('keydown', e => {
  if (e.key === 'Enter') sendAgentMessage();
});

loadNotes();
