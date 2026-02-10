document.addEventListener('DOMContentLoaded', () => {
    // --- DOM Elements ---
    const generationForm = document.getElementById('generation-form');
    const generateBtn = document.getElementById('generate-btn');
    const exportBtn = document.getElementById('export-btn');
    const editBtn = document.getElementById('edit-btn');
    const viewHistoryBtn = document.getElementById('view-history-btn');
    const statusArea = document.getElementById('status-area');
    const questionDisplay = document.getElementById('question-display');
    const markdownOutput = document.getElementById('markdown-output');
    
    // Elicitation Elements
    const elicitationArea = document.getElementById('elicitation-area');
    const elicitationQuestionEl = document.getElementById('elicitation-question');
    const elicitationInput = document.getElementById('elicitation-input');
    const sendElicitationBtn = document.getElementById('send-elicitation-btn');
    const rawTextInput = document.getElementById('raw-text-input');

    // Export Elements
    const exportFormatSelect = document.getElementById('export-format');

    // History Modal Elements
    const historyModal = document.getElementById('history-modal');
    const closeModalBtn = historyModal.querySelector('.close-button');
    const historyList = document.getElementById('history-list');
    const historyDetail = document.getElementById('history-detail');

    // Auth Elements (simple for MVP)
    const loginForm = document.getElementById('login-form');
    const usernameInput = document.getElementById('username');
    const passwordInput = document.getElementById('password');
    const loginStatus = document.getElementById('login-status');
    const userDisplay = document.getElementById('user-display');
    const logoutBtn = document.getElementById('logout-btn');


    let generatedQuestions = []; // To store the questions generated in a session (always the latest version)
    let currentElicitationSessionId = null; // To manage elicitation flow
    let authToken = null; // Store JWT token

    // --- Initial Setup ---
    checkLoginStatus();

    // --- Event Listeners ---
    generationForm.addEventListener('submit', handleGeneration);
    exportBtn.addEventListener('click', handleExport);
    editBtn.addEventListener('click', toggleEditMode);
    viewHistoryBtn.addEventListener('click', handleViewHistory);
    sendElicitationBtn.addEventListener('click', handleElicitationResponse);
    closeModalBtn.addEventListener('click', () => historyModal.style.display = 'none');
    window.addEventListener('click', (event) => {
        if (event.target == historyModal) {
            historyModal.style.display = 'none';
        }
    });
    // Auth Event Listeners
    if (loginForm) loginForm.addEventListener('submit', handleLogin);
    if (logoutBtn) logoutBtn.addEventListener('click', handleLogout);


    // --- Auth Functions ---
    async function checkLoginStatus() {
        // In a real app, this would check localStorage for a token and validate it
        // For this MVP, we just check if authToken is set (e.g. after successful login)
        if (authToken) {
            userDisplay.textContent = `Logged in as: ${localStorage.getItem('username') || 'user'}`;
            userDisplay.style.display = 'block';
            logoutBtn.style.display = 'block';
            loginForm.style.display = 'none';
        } else {
            userDisplay.style.display = 'none';
            logoutBtn.style.display = 'none';
            loginForm.style.display = 'block';
        }
    }

    async function handleLogin(event) {
        event.preventDefault();
        loginStatus.textContent = '';

        const username = usernameInput.value;
        const password = passwordInput.value;

        try {
            const response = await fetch('/token', {
                method: 'POST',
                headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
                body: new URLSearchParams({
                    username: username,
                    password: password
                })
            });

            if (!response.ok) {
                const errorData = await response.json();
                throw new Error(errorData.detail || '登录失败。');
            }

            const data = await response.json();
            authToken = data.access_token;
            localStorage.setItem('authToken', authToken); // Store token for simplicity
            localStorage.setItem('username', username);
            loginStatus.textContent = '登录成功！';
            loginStatus.style.color = 'green';
            checkLoginStatus();
        } catch (error) {
            loginStatus.textContent = `登录错误: ${error.message}`;
            loginStatus.style.color = 'red';
        }
    }

    function handleLogout() {
        authToken = null;
        localStorage.removeItem('authToken');
        localStorage.removeItem('username');
        loginStatus.textContent = '已登出。';
        loginStatus.style.color = 'black';
        checkLoginStatus();
        resetUI(); // Reset UI after logout
    }

    // --- Helper for Authenticated Fetch ---
    async function authenticatedFetch(url, options = {}) {
        if (!authToken) {
            showStatus('请先登录。', 'error');
            throw new Error('未认证用户。');
        }
        options.headers = {
            ...options.headers,
            'Authorization': `Bearer ${authToken}`
        };
        return fetch(url, options);
    }


    // --- Handlers ---

    async function handleGeneration(event) {
        event.preventDefault();
        
        resetUI(); 
        showStatus('正在处理请求，请稍候...', 'loading');
        generateBtn.disabled = true;

        const requestPayload = {
            raw_text_input: rawTextInput.value.trim(),
            user_id: "anonymous" // This will be overwritten by backend for authenticated users
        };
        
        try {
            const response = await authenticatedFetch('/v1/generate_question', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(requestPayload)
            });

            if (response.status === 422) { // Elicitation needed
                const data = await response.json();
                currentElicitationSessionId = data.session_id;
                displayElicitation(data.clarification_question.question);
                showStatus('需要澄清才能生成题目。', 'info');
                return; // Stop here, await elicitation
            }

            if (!response.ok) {
                const errorData = await response.json();
                throw new Error(errorData.detail || '生成题目时发生未知错误。');
            }

            const responseData = await response.json();
            const questions = Array.isArray(responseData) ? responseData : [responseData];

            generatedQuestions = questions;
            
            renderQuestionsAsHTML(generatedQuestions);
            hideStatus();
            exportBtn.disabled = false;
            editBtn.disabled = false;
            viewHistoryBtn.disabled = false;

        } catch (error) {
            showStatus(`错误: ${error.message}`, 'error');
        } finally {
            generateBtn.disabled = false;
        }
    }

    async function handleElicitationResponse() {
        if (!currentElicitationSessionId) { return; }

        const userResponse = elicitationInput.value.trim();
        if (!userResponse) {
            showStatus('请输入您的回答。', 'warning');
            return;
        }

        showStatus('发送回答中...', 'loading');
        sendElicitationBtn.disabled = true;

        try {
            const response = await authenticatedFetch(`/v1/elicitation/${currentElicitationSessionId}/respond`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ session_id: currentElicitationSessionId, user_response: userResponse })
            });

            if (!response.ok) {
                const errorData = await response.json();
                throw new Error(errorData.detail || '发送澄清回答时发生未知错误。');
            }

            const sessionStatus = await response.json();
            if (sessionStatus.is_ready_for_generation && sessionStatus.final_generation_request) {
                hideElicitation();
                showStatus('澄清完成，开始生成题目...', 'loading');
                await generateWithFinalizedRequest(sessionStatus.final_generation_request);
            } else if (!sessionStatus.is_ready_for_generation && sessionStatus.next_question && sessionStatus.next_question.question) {
                displayElicitation(sessionStatus.next_question.question);
                showStatus('还需要进一步澄清。', 'info');
            } else {
                showStatus('澄清会话状态异常。', 'error');
            }

        } catch (error) {
            showStatus(`错误: ${error.message}`, 'error');
        } finally {
            sendElicitationBtn.disabled = false;
        }
    }

    async function generateWithFinalizedRequest(finalRequestPayload) {
        showStatus('正在使用澄清后的信息生成题目...', 'loading');
        try {
            const response = await authenticatedFetch('/v1/generate_question', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(finalRequestPayload)
            });

            if (!response.ok) {
                const errorData = await response.json();
                throw new Error(errorData.detail || '生成题目时发生未知错误。');
            }

            const responseData = await response.json();
            const questions = Array.isArray(responseData) ? responseData : [responseData];

            generatedQuestions = questions;
            
            renderQuestionsAsHTML(generatedQuestions);
            hideStatus();
            exportBtn.disabled = false;
            editBtn.disabled = false;
            viewHistoryBtn.disabled = false;

        } catch (error) {
            showStatus(`错误: ${error.message}`, 'error');
        }
    }

    async function handleExport() {
        if (generatedQuestions.length === 0) {
            showStatus('没有可供导出的题目。', 'warning');
            return;
        }

        const format = exportFormatSelect.value;
        showStatus(`正在导出为 ${format.toUpperCase()}...`, 'loading');

        try {
            const response = await authenticatedFetch(`/v1/export/${format}`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(generatedQuestions)
            });

            if (!response.ok) {
                const errorData = await response.json();
                throw new Error(errorData.detail || '导出失败。');
            }
            
            if (format === 'pdf') {
                const blob = await response.blob();
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.style.display = 'none';
                a.href = url;
                a.download = `questions.${format}`;
                document.body.appendChild(a);
                a.click();
                window.URL.revokeObjectURL(url);
                showStatus(`已导出为 ${format.toUpperCase()}。`, 'info');
            } else if (format === 'json') {
                const jsonContent = await response.json();
                markdownOutput.textContent = JSON.stringify(jsonContent, null, 2);
                showStatus(`已导出为 ${format.toUpperCase()}。`, 'info');
            }
            else { // For markdown, latex
                const content = await response.text();
                markdownOutput.textContent = content;
                showStatus(`已导出为 ${format.toUpperCase()}。`, 'info');
            }

        } catch (error) {
            showStatus(`导出错误: ${error.message}`, 'error');
        }
    }

    async function toggleEditMode() {
        const isEditing = questionDisplay.contentEditable === 'true';
        if (isEditing) {
            showStatus('正在保存编辑...', 'loading');
            editBtn.disabled = true;
            generateBtn.disabled = true;
            exportBtn.disabled = true;
            viewHistoryBtn.disabled = true;

            const editedQuestionCards = questionDisplay.querySelectorAll('.question-card');
            const putRequests = [];

            for (const card of editedQuestionCards) {
                const questionId = card.querySelector('[data-question-id]').dataset.questionId;
                const editedStem = card.querySelector('.stem').textContent.replace('题目:', '').trim();
                const editedAnalysisStem = card.querySelector('.analysis').textContent.replace('解析:', '').trim();
                const editedCorrectAnswer = card.querySelector('.correct-answer-text').textContent.trim();

                const originalQuestion = generatedQuestions.find(q => q.id === questionId);
                if (originalQuestion) {
                    const updatedQuestion = JSON.parse(JSON.stringify(originalQuestion));
                    updatedQuestion.stem = editedStem;
                    updatedQuestion.analysis.stem = editedAnalysisStem;
                    
                    if (updatedQuestion.answer && (updatedQuestion.question_type === 'SINGLE_CHOICE' || updatedQuestion.question_type === 'MULTIPLE_CHOICE')) {
                        updatedQuestion.answer.correct_key = editedCorrectAnswer;
                    } else if (updatedQuestion.answer && updatedQuestion.question_type === 'ESSAY') {
                        updatedQuestion.answer.reference_answer = editedCorrectAnswer;
                    }
                    
                    putRequests.push(
                        authenticatedFetch(`/v1/questions/${questionId}`, { // Use authenticatedFetch
                            method: 'PUT',
                            headers: { 'Content-Type': 'application/json' },
                            body: JSON.stringify(updatedQuestion)
                        }).then(response => {
                            if (!response.ok) {
                                return response.json().then(err => { throw new Error(err.detail || `保存题目 ${questionId} 时发生未知错误。`); });
                            }
                            return response.json();
                        })
                    );
                }
            }
            
            try {
                const results = await Promise.all(putRequests);
                generatedQuestions = results;
                renderQuestionsAsHTML(generatedQuestions);
                showStatus('所有修改已保存并创建新版本。', 'success');
            } catch (error) {
                showStatus(`错误: ${error.message}`, 'error');
            } finally {
                editBtn.disabled = false;
                generateBtn.disabled = false;
                exportBtn.disabled = false;
                viewHistoryBtn.disabled = false;
                hideStatus();
            }

        }

        questionDisplay.contentEditable = isEditing ? 'false' : 'true';
        editBtn.textContent = isEditing ? '编辑题目' : '完成编辑';
        questionDisplay.classList.toggle('editing', !isEditing);
        
        if (!isEditing) {
            showStatus('编辑模式已开启。请直接修改题目内容。', 'info');
        } else {
            // For now, prompt for save on exit. In future, auto-save or explicit save button.
        }
    }

    async function handleViewHistory() {
        if (generatedQuestions.length === 0) {
            showStatus('请先生成题目才能查看历史。', 'warning');
            return;
        }
        
        const targetQuestion = generatedQuestions[0];
        if (!targetQuestion) {
            showStatus('没有可查看历史的题目。', 'warning');
            return;
        }

        showStatus(`正在加载题目 ${targetQuestion.id} 的历史版本...`, 'loading');
        historyModal.style.display = 'block';

        try {
            const response = await authenticatedFetch(`/v1/questions/${targetQuestion.id}/versions`); // Use authenticatedFetch
            if (!response.ok) {
                const errorData = await response.json();
                throw new Error(errorData.detail || '加载历史版本失败。');
            }
            const history = await response.json();
            renderHistoryList(targetQuestion.id, history);
            showStatus('历史版本已加载。', 'success');
        } catch (error) {
            showStatus(`错误: ${error.message}`, 'error');
            historyModal.style.display = 'none';
        } finally {
            hideStatus();
        }
    }

    async function handleRollback(questionId, versionId) {
        if (!confirm(`确定要将题目 ${questionId} 回滚到版本 ${versionId} 吗？`)) {
            return;
        }
        showStatus(`正在回滚题目 ${questionId} 到版本 ${versionId}...`, 'loading');
        
        try {
            const response = await authenticatedFetch(`/v1/questions/${questionId}/rollback`, { // Use authenticatedFetch
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ version_id: versionId })
            });

            if (!response.ok) {
                const errorData = await response.json();
                throw new Error(errorData.detail || `回滚题目 ${questionId} 失败。`);
            }

            const rolledBackQuestion = await response.json();
            const index = generatedQuestions.findIndex(q => q.id === questionId);
            if (index !== -1) {
                generatedQuestions[index] = rolledBackQuestion;
            }
            renderQuestionsAsHTML(generatedQuestions);
            historyModal.style.display = 'none';
            showStatus(`题目 ${questionId} 已成功回滚到版本 ${versionId}。`, 'success');

        } catch (error) {
            showStatus(`回滚错误: ${error.message}`, 'error');
        } finally {
            hideStatus();
        }
    }


    // --- UI Helper Functions ---

    function resetUI() {
        generatedQuestions = [];
        questionDisplay.innerHTML = '<p class="placeholder">生成的题目将在此处显示。</p>';
        markdownOutput.textContent = '';
        exportBtn.disabled = true;
        editBtn.disabled = true;
        viewHistoryBtn.disabled = true;
        questionDisplay.contentEditable = 'false';
        questionDisplay.classList.remove('editing');
        editBtn.textContent = '编辑题目';
        hideStatus();
        hideElicitation();
        currentElicitationSessionId = null;
        rawTextInput.value = '';
        historyList.innerHTML = '';
        historyDetail.innerHTML = '';
    }

    function showStatus(message, type) {
        statusArea.textContent = message;
        statusArea.className = `status ${type}`;
        statusArea.style.display = 'block';
    }

    function hideStatus() {
        statusArea.style.display = 'none';
        statusArea.className = 'status';
    }

    function displayElicitation(question) {
        elicitationQuestionEl.textContent = question;
        elicitationArea.style.display = 'block';
        elicitationInput.value = '';
        elicitationInput.focus();
    }

    function hideElicitation() {
        elicitationArea.style.display = 'none';
    }

    function renderQuestionAsHTML(question, index = 0) {
        const article = document.createElement('article');
        article.className = 'question-card';
        article.id = `question-${question.id}`;
        article.setAttribute('data-question-id', question.id);

        const qNum = document.createElement('h3');
        qNum.textContent = `题目 ${index + 1}`;
        article.appendChild(qNum);

        const stemDiv = document.createElement('div');
        stemDiv.className = 'stem';
        stemDiv.innerHTML = `<strong>题目:</strong> ${question.stem}`;
        article.appendChild(stemDiv);

        if (question.answer && question.answer.options && question.answer.options.length > 0) {
            const optionsUl = document.createElement('ul');
            optionsUl.className = 'options';
            question.answer.options.forEach(opt => {
                const li = document.createElement('li');
                li.innerHTML = `<strong>${opt.key}:</strong> ${opt.value}`;
                optionsUl.appendChild(li);
            });
            article.appendChild(optionsUl);
        }

        const answerDiv = document.createElement('div');
        answerDiv.className = 'answer';
        const correctAnswer = question.answer.correct_key || question.answer.reference_answer || '未提供';
        answerDiv.innerHTML = `<strong>正确答案:</strong> <span class="correct-answer-text">${correctAnswer}</span>`;
        article.appendChild(answerDiv);

        const analysisDiv = document.createElement('div');
        analysisDiv.className = 'analysis';
        analysisDiv.innerHTML = `<strong>解析:</strong> ${question.analysis.stem || '未提供解析。'}`;
        if (question.analysis && question.analysis.steps && question.analysis.steps.length > 0) {
            const stepsOl = document.createElement('ol');
            stepsOl.className = 'analysis-steps';
            question.analysis.steps.forEach(step => {
                const li = document.createElement('li');
                li.textContent = step;
                stepsOl.appendChild(li);
            });
            analysisDiv.appendChild(stepsOl);
        }
        article.appendChild(analysisDiv);

        return article;
    }

    function renderQuestionsAsHTML(questions) {
        questionDisplay.innerHTML = '';
        if (questions && questions.length > 0) {
            questions.forEach((question, index) => {
                const questionElement = renderQuestionAsHTML(question, index);
                questionDisplay.appendChild(questionElement);
            });
        } else {
            questionDisplay.innerHTML = '<p class="placeholder">未生成题目。</p>';
        }
    }

    async function renderHistoryList(questionId, history) {
        historyList.innerHTML = '';
        historyDetail.innerHTML = '';
        
        if (history.length === 0) {
            historyList.innerHTML = '<p style="padding: 1rem;">没有历史版本。</p>';
            return;
        }

        const ul = document.createElement('ul');
        history.forEach(version => {
            const li = document.createElement('li');
            li.dataset.versionId = version.version_id;
            li.dataset.questionId = questionId;
            const date = new Date(version.created_at).toLocaleString();
            li.textContent = `版本 ${version.version_id.substring(0, 8)}... (${date})`;
            li.addEventListener('click', () => displayHistoryDetail(questionId, version.version_id));
            ul.appendChild(li);
        });
        historyList.appendChild(ul);

        if (history.length > 0) {
            displayHistoryDetail(questionId, history[0].version_id);
        }
    }

    async function displayHistoryDetail(questionId, versionId) {
        const prevSelected = historyList.querySelector('li.selected');
        if (prevSelected) prevSelected.classList.remove('selected');
        
        const currentSelected = historyList.querySelector(`li[data-version-id="${versionId}"]`);
        if (currentSelected) currentSelected.classList.add('selected');

        historyDetail.innerHTML = '<p>加载中...</p>';
        showStatus(`正在加载版本 ${versionId.substring(0,8)}...`, 'loading');

        try {
            const response = await authenticatedFetch(`/v1/questions/${questionId}/versions/${versionId}`);
            if (!response.ok) {
                const errorData = await response.json();
                throw new Error(errorData.detail || '加载版本详情失败。');
            }
            const versionData = await response.json();
            
            historyDetail.innerHTML = '';
            
            const article = renderQuestionAsHTML(versionData, -1);
            historyDetail.appendChild(article);

            const rollbackBtn = document.createElement('button');
            rollbackBtn.textContent = `回滚到此版本 (${versionId.substring(0, 8)}...)`;
            rollbackBtn.className = 'rollback-btn';
            rollbackBtn.addEventListener('click', () => handleRollback(questionId, versionId));
            historyDetail.appendChild(rollbackBtn);

            hideStatus();
        } catch (error) {
            historyDetail.innerHTML = `<p style="color: var(--error-color);">加载版本详情错误: ${error.message}</p>`;
            showStatus(`加载版本详情错误: ${error.message}`, 'error');
        } finally {
            hideStatus();
        }
    }
});