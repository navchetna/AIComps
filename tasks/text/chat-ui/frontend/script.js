
// --- UI Elements ---
const menuBtn = document.getElementById('menu-btn');
const userBtn = document.getElementById('user-btn');
const menuPopup = document.getElementById('menu-popup');
const userPopup = document.getElementById('user-popup');
const sendBtn = document.getElementById('send-btn');
const userQuery = document.getElementById('user-query');
const chatHistory = document.getElementById('chat-history');

let sessionMessages = [];

// --- Popup Logic (Existing) ---
menuBtn.onclick = (e) => {
    e.stopPropagation();
    menuPopup.classList.toggle('hidden');
    userPopup.classList.add('hidden');
};

userBtn.onclick = (e) => {
    e.stopPropagation();
    userPopup.classList.toggle('hidden');
    menuPopup.classList.add('hidden');
};

document.addEventListener('click', (e) => {
    if (!menuBtn.contains(e.target) && !menuPopup.contains(e.target)) {
        menuPopup.classList.add('hidden');
    }
    if (!userBtn.contains(e.target) && !userPopup.contains(e.target)) {
        userPopup.classList.add('hidden');
    }
});

// --- Chat UI Helpers ---
function appendMessage(role, text, timestamp) {
    const msgDiv = document.createElement('div');
    msgDiv.className = `chat-message ${role}`;

    const icon = document.createElement('img');
    icon.className = 'chat-icon';
    icon.src = role === 'user' ? 'assets/user.png' : 'assets/agent.png';
    icon.alt = role;

    const meta = document.createElement('div');
    meta.className = 'chat-meta';
    const dateObj = timestamp ? new Date(timestamp) : new Date();
    meta.textContent = dateObj.toLocaleString();

    const bubble = document.createElement('div');
    bubble.className = 'chat-bubble';
    
    // Create a dedicated container for text so we don't overwrite prepended tables
    const textContent = document.createElement('div');
    textContent.className = 'bubble-text-content';
    textContent.innerHTML = text ? marked.parse(text) : "";
    
    bubble.appendChild(textContent);
    msgDiv.appendChild(meta);
    msgDiv.appendChild(icon);
    msgDiv.appendChild(bubble);
    chatHistory.appendChild(msgDiv);
    
    chatHistory.scrollTop = chatHistory.scrollHeight;
    return bubble; 
}

// Helper to generate the Table HTML
function createReferenceTableHTML(docs) {
    const rows = docs.map(doc => `
        <tr>
            <td>${doc.text.substring(0, 150)}...</td>
            <td class="ref-file">${doc.metadata.filename || 'Unknown'}</td>
        </tr>
    `).join('');

    return `
        <details class="reference-dropdown">
            <summary>Source References (Top ${docs.length})</summary>
            <div class="table-container">
                <table class="ref-table">
                    <thead>
                        <tr>
                            <th>Text Snippet</th>
                            <th>Filename</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${rows}
                    </tbody>
                </table>
            </div>
        </details>
    `;
}

// --- API Calls (Existing) ---
async function backendRetrieval(query) {
    try {
        const response = await fetch('http://localhost:5431/api/retrieval', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ text: query })
        });
        return await response.json();
    } catch (error) {
        console.error("Retrieval Error:", error);
        return { result: "Error connecting to retrieval service.", docs: [] };
    }
}

function backendVLLMStreamSSE(query, context, onChunk, onDone) {
    fetch('http://localhost:5431/api/vllm', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ query: query, context: context })
    }).then(res => {
        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';

        function read() {
            reader.read().then(({ done, value }) => {
                if (done) { if (onDone) onDone(); return; }
                buffer += decoder.decode(value, { stream: true });
                let lines = buffer.split('\n');
                buffer = lines.pop(); 
                for (let line of lines) {
                    const cleanLine = line.trim();
                    if (!cleanLine || cleanLine === 'data: [DONE]') continue;
                    if (cleanLine.startsWith('data: ')) {
                        const jsonStr = cleanLine.slice(6);
                        try {
                            const parsed = JSON.parse(jsonStr);
                            const content = parsed.choices[0].delta.content || "";
                            if (content) onChunk(content);
                        } catch (e) { onChunk(jsonStr); }
                    }
                }
                read();
            });
        }
        read();
    }).catch(err => {
        onChunk("I encountered an error connecting to the AI server.");
        if (onDone) onDone();
    });
}

// --- Main Chat Logic (Updated for Reference Table) ---
function sendQuery() {
    const query = userQuery.value.trim();
    if (!query) return;

    const now = new Date();
    appendMessage('user', query, now);
    sessionMessages.push({ role: 'user', content: query, timestamp: now });
    userQuery.value = '';

    backendRetrieval(query).then(retrievalResult => {
        const context = retrievalResult.result || "No specific context found.";
        const docs = retrievalResult.docs || [];
        
        const bubble = appendMessage('agent', '', new Date());
        const textContentDiv = bubble.querySelector('.bubble-text-content');

        // PREPEND the reference table so it stays at the top
        if (docs.length > 0) {
            const tableWrapper = document.createElement('div');
            tableWrapper.innerHTML = createReferenceTableHTML(docs);
            bubble.insertBefore(tableWrapper, textContentDiv);
        }

        let fullAgentResponse = "";
        backendVLLMStreamSSE(query, context, (chunk) => {
            fullAgentResponse += chunk;
            textContentDiv.innerHTML = marked.parse(fullAgentResponse);
            chatHistory.scrollTop = chatHistory.scrollHeight;
        }, () => {
            sessionMessages.push({ 
                role: 'agent', 
                content: fullAgentResponse, 
                timestamp: new Date() 
            });
        });
    });
}

// --- Event Listeners & Menu Actions (Existing) ---
sendBtn.onclick = sendQuery;
userQuery.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') { sendQuery(); e.preventDefault(); }
});

document.getElementById('new-chat').onclick = () => {
    chatHistory.innerHTML = '';
    sessionMessages = [];
};

document.getElementById('save-chat').onclick = () => {
    const chatName = prompt('Enter a name for this chat session:');
    if (chatName) {
        let history = JSON.parse(localStorage.getItem('chatHistory') || '{}');
        history[chatName] = sessionMessages;
        localStorage.setItem('chatHistory', JSON.stringify(history));
        alert('Chat saved!');
    }
};

document.getElementById('history').onclick = () => {
    let history = JSON.parse(localStorage.getItem('chatHistory') || '{}');
    let names = Object.keys(history);
    if (names.length === 0) { alert('No saved sessions.'); return; }
    let pick = prompt('Saved sessions:\n' + names.join('\n') + '\n\nEnter name to load:');
    if (pick && history[pick]) {
        chatHistory.innerHTML = '';
        sessionMessages = history[pick];
        sessionMessages.forEach(m => appendMessage(m.role, m.content, m.timestamp));
    }
};

document.getElementById('delete-chat').onclick = () => {
    let history = JSON.parse(localStorage.getItem('chatHistory') || '{}');
    let names = Object.keys(history);
    if (names.length === 0) return;
    let pick = prompt('Enter name to delete:\n' + names.join('\n'));
    if (pick && history[pick]) {
        delete history[pick];
        localStorage.setItem('chatHistory', JSON.stringify(history));
        alert('Deleted!');
    }
};