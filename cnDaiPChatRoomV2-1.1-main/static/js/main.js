document.addEventListener('DOMContentLoaded', () => {
    // Elements
    const loginScreen = document.getElementById('login-screen');
    const registerScreen = document.getElementById('register-screen');
    const chatScreen = document.getElementById('chat-screen');
    const serverSelect = document.getElementById('server-select');
    const refreshServerBtn = document.getElementById('refresh-server-btn');
    const loginBtn = document.getElementById('login-btn');
    const nicknameInput = document.getElementById('nickname-input');
    const usernameInput = document.getElementById('username-input');
    const passwordInput = document.getElementById('password-input');
    const loginError = document.getElementById('login-error');
    const registerLink = document.getElementById('register-link');
    const loginLink = document.getElementById('login-link');
    const registerBtn = document.getElementById('register-btn');
    const regUsernameInput = document.getElementById('reg-username-input');
    const regPasswordInput = document.getElementById('reg-password-input');
    const regConfirmInput = document.getElementById('reg-confirm-input');
    const registerError = document.getElementById('register-error');
    
    const myAvatar = document.getElementById('my-avatar');
    const myNickname = document.getElementById('my-nickname');
    const onlineUsersList = document.getElementById('online-users');
    const userCount = document.getElementById('user-count');
    const logoutBtn = document.getElementById('logout-btn');
    // Create and add data management button
    const dataManageBtn = document.createElement('button');
    dataManageBtn.id = 'data-manage-btn';
    dataManageBtn.className = 'logout-btn';
    dataManageBtn.innerHTML = '<span>⚙️</span> 数据管理';
    // Insert before logout button in its parent container
    const sidebarFooter = logoutBtn.parentElement;
    if (sidebarFooter) {
        sidebarFooter.insertBefore(dataManageBtn, logoutBtn);
    }
    
    const chatMessages = document.getElementById('chat-messages');
    const messageInput = document.getElementById('message-input');
    const sendBtn = document.getElementById('send-btn');
    const emojiBtn = document.getElementById('emoji-btn');
    const emojiPicker = document.getElementById('emoji-picker');
    
    let ws = null;
    let currentUser = '';

    // 1. Load Config
    function loadServerConfig() {
        // Add loading animation or visual feedback if needed
        refreshServerBtn.classList.add('rotating'); // Assuming we might add a rotation class later
        serverSelect.innerHTML = '<option value="" disabled selected>加载中...</option>';
        serverSelect.disabled = true;

        fetch('/api/config')
            .then(response => response.json())
            .then(data => {
                serverSelect.innerHTML = '';
                if (data.servers && data.servers.length > 0) {
                    data.servers.forEach(server => {
                        const option = document.createElement('option');
                        option.value = server.address; // Use 'address' from JSON
                        option.textContent = server.name;
                        serverSelect.appendChild(option);
                    });

                    // Auto Login Check
                    const session = localStorage.getItem('chat_session');
                    if (session) {
                        try {
                            const { nickname, serverUrl } = JSON.parse(session);
                            if (nickname && serverUrl) {
                                nicknameInput.value = nickname;
                                serverSelect.value = serverUrl;
                                // If server not in list (e.g. IP changed), value might be empty, so check
                                if (!serverSelect.value) {
                                    // Fallback: add option or just clear session
                                    // For now, clear session if server unavailable
                                    localStorage.removeItem('chat_session');
                                } else {
                                    // Only auto-login on initial load, not on manual refresh
                                    // We can distinguish if needed, but for now keep it simple
                                    // Or maybe we shouldn't auto-login on refresh? 
                                    // Let's just restore selection.
                                }
                            }
                        } catch (e) {
                            localStorage.removeItem('chat_session');
                        }
                    }

                } else {
                    const option = document.createElement('option');
                    option.text = "无法加载服务器列表";
                    serverSelect.appendChild(option);
                }
            })
            .catch(err => {
                console.error('Error loading config:', err);
                serverSelect.innerHTML = '<option>加载失败</option>';
            })
            .finally(() => {
                serverSelect.disabled = false;
                refreshServerBtn.classList.remove('rotating');
                
                // Try to restore session if we are on the login screen
                const session = localStorage.getItem('chat_session');
                if (session && !ws) {
                     try {
                        const { nickname, serverUrl } = JSON.parse(session);
                        if (serverUrl && Array.from(serverSelect.options).some(opt => opt.value === serverUrl)) {
                             serverSelect.value = serverUrl;
                             if (nickname) nicknameInput.value = nickname;
                        }
                     } catch(e) {}
                }
            });
    }

    // Initial Load
    loadServerConfig();

    // Refresh Button Event
    refreshServerBtn.addEventListener('click', (e) => {
        e.preventDefault();
        loadServerConfig();
    });

    // 2. User Authentication
    // Register Link Event
    registerLink.addEventListener('click', (e) => {
        e.preventDefault(); // Prevent default link behavior
        loginScreen.classList.remove('active');
        registerScreen.classList.add('active');
        registerError.textContent = '';
    });

    // Login Link Event
    loginLink.addEventListener('click', (e) => {
        e.preventDefault(); // Prevent default link behavior
        registerScreen.classList.remove('active');
        loginScreen.classList.add('active');
        loginError.textContent = '';
    });

    // Login Logic
    loginBtn.addEventListener('click', performLogin);
    nicknameInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') performLogin();
    });
    usernameInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') performLogin();
    });
    passwordInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') performLogin();
    });

    // Register Logic
    registerBtn.addEventListener('click', performRegister);
    regUsernameInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') performRegister();
    });
    regPasswordInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') performRegister();
    });
    regConfirmInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') performRegister();
    });

    // Load Users from Local Storage
    function loadUsers() {
        const users = localStorage.getItem('chat_users');
        return users ? JSON.parse(users) : [];
    }

    // Save Users to Local Storage
    function saveUsers(users) {
        localStorage.setItem('chat_users', JSON.stringify(users));
    }

    function performRegister() {
        const username = regUsernameInput.value.trim();
        const password = regPasswordInput.value;
        const confirmPassword = regConfirmInput.value;

        // Validate inputs
        if (!username) {
            showRegisterError('请输入用户名');
            return;
        }
        if (!password) {
            showRegisterError('请输入密码');
            return;
        }
        if (password.length < 6) {
            showRegisterError('密码长度至少为6个字符');
            return;
        }
        if (password !== confirmPassword) {
            showRegisterError('两次输入的密码不一致');
            return;
        }

        // Send registration request to backend
        fetch('/api/register', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                username: username,
                password: password
            })
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                showRegisterError('注册成功！请登录。', 'success');
                setTimeout(() => {
                    registerScreen.classList.remove('active');
                    loginScreen.classList.add('active');
                }, 1500);
            } else {
                showRegisterError(data.message || '注册失败');
            }
        })
        .catch(error => {
            console.error('Registration error:', error);
            showRegisterError('注册失败，请稍后重试');
        });
        setTimeout(() => {
            registerScreen.classList.remove('active');
            loginScreen.classList.add('active');
            // Auto-fill login fields
            usernameInput.value = username;
        }, 1500);
    }

    async function performLogin() {
        const nickname = nicknameInput.value.trim();
        const username = usernameInput.value.trim();
        const password = passwordInput.value;
        const serverUrl = serverSelect.value;

        // Validate inputs
        if (!nickname) {
            showError('请输入昵称');
            return;
        }
        if (!username) {
            showError('请输入用户名');
            return;
        }
        if (!password) {
            showError('请输入密码');
            return;
        }
        if (!serverUrl) {
            showError('请选择服务器');
            return;
        }

        loginError.textContent = '正在连接...';
        
        // Validate user with backend API
        try {
            const response = await fetch('/api/login', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    username: username,
                    password: password
                })
            });
            
            const result = await response.json();
            
            if (!result.success) {
                showError(result.message);
                return;
            }
        } catch (error) {
            showError('登录失败，请检查网络连接或稍后重试');
            return;
        }
        
        // Connect to WebSocket
        try {
            // Append nickname to URL
            const url = new URL(serverUrl);
            url.searchParams.append('nickname', nickname);
            
            ws = new WebSocket(url.toString());

            ws.onopen = () => {
                currentUser = nickname;
                // Save session
                localStorage.setItem('chat_session', JSON.stringify({
                    nickname: nickname,
                    username: username,
                    serverUrl: serverUrl
                }));
                showError(''); // Clear error
                enterChat();
            };

            ws.onmessage = (event) => {
                const data = JSON.parse(event.data);
                handleMessage(data);
            };

            ws.onclose = (event) => {
                if (event.code === 1008) {
                    showError('连接断开: ' + event.reason);
                    exitChat();
                } else {
                    // Normal close or unexpected
                    console.log('Disconnected', event);
                    // Only show error if we were in chat
                    if (loginScreen.style.display === 'none') {
                        alert('与服务器断开连接');
                        exitChat();
                    }
                }
            };

            ws.onerror = (error) => {
                console.error('WebSocket Error:', error);
                showError('连接发生错误，请检查服务器地址');
            };

        } catch (e) {
            showError('无法连接到服务器: ' + e.message);
        }
    }

    function showError(msg) {
        loginError.textContent = msg;
    }

    function showRegisterError(msg, type = 'error') {
        registerError.textContent = msg;
        registerError.className = type === 'success' ? 'success-msg' : 'error-msg';
    }

    function enterChat() {
        loginScreen.classList.remove('active');
        chatScreen.classList.add('active');
        myNickname.textContent = currentUser;
        myAvatar.textContent = currentUser.substring(0, 1).toUpperCase();
        
        // Focus input
        messageInput.focus();
    }

    function exitChat() {
        if (ws) {
            ws.close();
            ws = null;
        }
        chatScreen.classList.remove('active');
        loginScreen.classList.add('active');
        chatMessages.innerHTML = ''; // Clear history
        onlineUsersList.innerHTML = '';
        currentUser = '';
    }

    logoutBtn.addEventListener('click', () => {
        localStorage.removeItem('chat_session');
        exitChat();
    });

    dataManageBtn.addEventListener('click', () => {
        // Data management functionality
        const users = loadUsers();
        const session = localStorage.getItem('chat_session');
        const currentSession = session ? JSON.parse(session) : null;
        
        let message = '当前登录用户: ' + (currentSession ? currentSession.username : '未登录') + '\n\n';
        message += '注册用户列表:\n';
        message += users.map((user, index) => `${index + 1}. ${user.username} (${user.nickname})`).join('\n');
        message += '\n\n是否要清除所有用户数据？';
        
        if (confirm(message)) {
            // Clear all user data
            localStorage.removeItem('chat_users');
            alert('用户数据已清除');
        }
    });

    // 3. Chat Logic
    sendBtn.addEventListener('click', sendMessage);
    messageInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });

    function sendMessage() {
        if (!ws || ws.readyState !== WebSocket.OPEN) return;
        
        const content = messageInput.value.trim();
        if (!content) return;

        const message = {
            type: 'text', // Server will re-classify if command
            content: content,
            timestamp: new Date().toISOString()
        };

        ws.send(JSON.stringify(message));
        messageInput.value = '';
        
        // Hide emoji picker if open
        emojiPicker.classList.add('hidden');
    }

    function handleMessage(data) {
        // Scroll to bottom logic
        const shouldScroll = chatMessages.scrollTop + chatMessages.clientHeight === chatMessages.scrollHeight;

        if (data.type === 'system') {
            renderSystemMessage(data);
            if (data.online_users) {
                updateOnlineUsers(data.online_users);
            }
        } else if (data.type === 'ai_stream_update') {
            // Handle streaming AI response
            const contentDiv = document.getElementById(`ai-content-${data.id}`);
            if (contentDiv) {
                // Check if it's the first chunk (still has "AI thinking" text)
                if (contentDiv.dataset.streaming === "false") {
                    contentDiv.textContent = ""; // Clear "Thinking..."
                    contentDiv.dataset.streaming = "true";
                    contentDiv.style.color = "#2d3436"; // Reset color to normal text
                    contentDiv.style.borderTop = "none";
                    contentDiv.style.paddingTop = "0";
                }
                // Append chunk
                // Simple text append. For markdown, we'd need a parser.
                // We'll preserve whitespace by using textContent + style="white-space: pre-wrap" in CSS or inline
                contentDiv.textContent += data.content;
                
                // Auto scroll if near bottom
                chatMessages.scrollTop = chatMessages.scrollHeight;
            }
        } else if (data.type === 'weather') {
            renderUserMessage(data);
            // Set weather background
            if (data.weather_info) {
                setWeatherBackground(data.weather_info.current_weather);
            }
        } else {
            renderUserMessage(data);
        }

        // Auto scroll
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }

    function renderSystemMessage(data) {
        const div = document.createElement('div');
        div.className = 'message system';
        
        // 如果是用户加入聊天室的消息，添加功能提示
        if (data.content.includes('加入了聊天室') && data.content.includes(currentUser)) {
            div.innerHTML = `
                <div class="content">${escapeHtml(data.content)}</div>
                <div class="content" style="margin-top: 10px; font-size: 0.85rem;">
                    尝试发送: <br>
                    • @AI 音乐 [歌曲名] - 播放音乐<br>
                    • @AI 电影 url - 播放电影<br>
                    • @AI 天气 [地点] - 查询天气<br>
                    • @AI 新闻 - 获取热点新闻<br>
                    • @AI 展示本周用户活跃度的饼图 - 查看数据报表<br>
                    • @川小农 [message] - 与AI对话（旧版命令）<br>
                    • @天气 [地点] - 查询天气（旧版命令）<br>
                    • @音乐 [歌曲名] - 播放音乐（旧版命令）<br>
                    • @新闻 - 获取热点新闻（旧版命令）<br>
                    • @电影 [url] - 分享电影（旧版命令）
                </div>
            `;
        } else {
            div.innerHTML = `<div class="content">${escapeHtml(data.content)}</div>`;
        }
        
        chatMessages.appendChild(div);
    }

    function renderUserMessage(data) {
        const isSelf = data.sender === currentUser;
        const div = document.createElement('div');
        div.className = `message ${isSelf ? 'self' : 'other'}`;
        
        const time = new Date().toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'});
        
        let contentHtml = '';
        
        if (data.type === 'movie') {
            // Video Player with Iframe
            const parseUrl = "https://jx.m3u8.tv/jiexi/?url=" + data.content;
            contentHtml = `
                <div class="message-card" style="width: 420px; max-width: 100%;">
                    <div style="padding: 10px; font-weight: bold; border-bottom: 1px solid #eee; display: flex; align-items: center; gap: 5px;">
                        <span>🎬</span> 电影分享
                    </div>
                    <div style="position: relative; width: 100%; padding-top: 100%;">
                        <iframe 
                            src="${escapeHtml(parseUrl)}" 
                            style="position: absolute; top: 0; left: 0; width: 100%; height: 100%; border: none;" 
                            allowfullscreen
                            allow="autoplay; encrypted-media"
                        ></iframe>
                    </div>
                    <div style="padding: 8px; font-size: 0.8rem; color: #666; word-break: break-all;">
                        源地址: ${escapeHtml(data.content)}
                    </div>
                </div>
            `;
        } else if (data.type === 'ai_chat') {
            // AI Message Style - Initial State
            // data.content here is the original user query, or empty
            // data.id is the unique ID for this session
            contentHtml = `
                <div class="content">
                    <div style="display: flex; align-items: center; gap: 8px; margin-bottom: 8px;">
                        <div class="avatar-small" style="background: #00cec9;">AI</div>
                        <span style="color: #00cec9; font-weight: bold;">川小农</span>
                    </div>
                    <div id="ai-content-${data.id}" data-streaming="false" style="font-size: 0.95rem; line-height: 1.6; color: #666; white-space: pre-wrap;">
                        🤖 AI 正在思考中...
                    </div>
                </div>
            `;
        } else if (data.type === 'music') {
            // Music Player Card
            const musicInfo = data.music_info || {};
            contentHtml = `
                <div class="message-card" style="width: 400px; max-width: 100%;">
                    <div style="padding: 15px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white;">
                        <div style="display: flex; align-items: center; gap: 15px; margin-bottom: 15px;">
                            ${musicInfo.picUrl ? `
                                <img src="${escapeHtml(musicInfo.picUrl)}" style="width: 80px; height: 80px; border-radius: 8px; object-fit: cover; box-shadow: 0 4px 10px rgba(0,0,0,0.3);" />
                            ` : `
                                <div style="width: 80px; height: 80px; border-radius: 8px; background: rgba(255,255,255,0.2); display: flex; align-items: center; justify-content: center; font-size: 3rem;">🎵</div>
                            `}
                            <div style="flex: 1;">
                                <h3 style="margin: 0; font-size: 1.2rem; font-weight: bold;">${escapeHtml(musicInfo.name || '未知歌曲')}</h3>
                                <p style="margin: 5px 0 0 0; opacity: 0.9;">${escapeHtml(musicInfo.artist || '未知歌手')}</p>
                                <p style="margin: 5px 0 0 0; font-size: 0.8rem; opacity: 0.8;">${escapeHtml(musicInfo.album || '未知专辑')}</p>
                            </div>
                        </div>
                        
                        <!-- Music Controls -->
                        <div style="margin-bottom: 15px;">
                            <audio id="audio-${musicInfo.songId}" src="${escapeHtml(musicInfo.url || '')}" controls style="width: 100%; background: rgba(255,255,255,0.2); border-radius: 20px; padding: 5px; outline: none;">
                                您的浏览器不支持音频播放
                            </audio>
                            <div id="audio-error-${musicInfo.songId}" style="display: none; color: white; text-align: center; margin-top: 10px; font-size: 0.9rem;">
                                ❌ 音频加载失败，请尝试其他歌曲
                            </div>
                            <script>
                                (function() {
                                    const audio = document.getElementById('audio-${musicInfo.songId}');
                                    const errorDiv = document.getElementById('audio-error-${musicInfo.songId}');
                                    if (audio) {
                                        audio.addEventListener('error', function() {
                                            errorDiv.style.display = 'block';
                                        });
                                    }
                                })();
                            </script>
                        </div>
                         

                    </div>
                </div>
            `;
        } else if (data.type === 'news') {
            // News List Card
            const newsList = data.news_info || [];
            let newsItemsHtml = '';
            
            // Only show top 10 news items
            const topNews = newsList.slice(0, 10);
            
            topNews.forEach((news, index) => {
                newsItemsHtml += `
                    <div style="margin-bottom: 15px; padding-bottom: 15px; border-bottom: 1px solid #eee;">
                        <div style="display: flex; gap: 10px; align-items: flex-start;">
                            <div style="font-weight: bold; color: #667eea; min-width: 20px;">${index + 1}</div>
                            <div style="flex: 1;">
                                <a href="${escapeHtml(news.url || '#')}" target="_blank" style="text-decoration: none; color: #333; font-weight: bold; font-size: 0.95rem;">
                                    ${escapeHtml(news.title || '无标题')}
                                </a>
                                ${news.desc ? `<p style="margin: 5px 0 0 0; font-size: 0.85rem; color: #666; line-height: 1.4;">${escapeHtml(news.desc)}</p>` : ''}
                                ${news.img ? `<img src="${escapeHtml(news.img)}" style="max-width: 100%; height: auto; border-radius: 5px; margin-top: 5px;" />` : ''}
                                ${news.hot ? `<span style="font-size: 0.8rem; color: #ff6b6b; margin-top: 5px; display: inline-block;">🔥 ${escapeHtml(news.hot)}</span>` : ''}
                            </div>
                        </div>
                    </div>
                `;
            });
            
            contentHtml = `
                <div class="message-card" style="width: 500px; max-width: 100%;">
                    <div style="padding: 15px; background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%); color: white;">
                        <div style="display: flex; align-items: center; gap: 10px; margin-bottom: 15px;">
                            <div style="font-size: 1.5rem;">📰</div>
                            <h2 style="margin: 0; font-size: 1.3rem;">今日热点新闻</h2>
                        </div>
                        <div style="max-height: 500px; overflow-y: auto; background: white; color: #333; padding: 10px; border-radius: 8px;">
                            ${newsItemsHtml}
                            ${topNews.length === 0 ? '<p style="text-align: center; color: #999; padding: 20px;">暂无新闻信息</p>' : ''}
                        </div>
                    </div>
                </div>
            `;
        } else if (data.type === 'report') {
            // Data Report Card
            const reportInfo = data.report_info || {};
            const reportData = reportInfo.data || {};
            
            contentHtml = `
                <div class="message-card" style="width: 400px; max-width: 100%;">
                    <div style="padding: 15px; background: linear-gradient(135deg, #00b09b 0%, #96c93d 100%); color: white;">
                        <div style="display: flex; align-items: center; gap: 10px; margin-bottom: 15px;">
                            <div style="font-size: 1.5rem;">📊</div>
                            <h2 style="margin: 0; font-size: 1.3rem;">${escapeHtml(reportInfo.report_type || '数据报表')}</h2>
                        </div>
                        <div style="background: white; color: #333; padding: 15px; border-radius: 8px;">
                            <div style="margin-bottom: 15px;">
                                <strong>时间范围:</strong> ${escapeHtml(reportInfo.time_range || '本周')}<br>
                                <strong>图表类型:</strong> ${escapeHtml(reportInfo.chart_type || '饼图')}
                            </div>
                            <div style="border-top: 1px solid #eee; padding-top: 15px;">
                                ${reportData.labels ? `
                                    <div style="max-height: 300px; overflow-y: auto;">
                                        ${reportData.labels.map((label, index) => `
                                            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; padding: 8px; background: #f8f9fa; border-radius: 5px;">
                                                <span style="font-weight: bold;">${escapeHtml(label)}</span>
                                                <span style="color: #00b09b;">${reportData.data[index]}</span>
                                            </div>
                                        `).join('')}
                                    </div>
                                ` : '<p style="text-align: center; color: #999; padding: 20px;">暂无数据</p>'}
                            </div>
                        </div>
                    </div>
                </div>
            `;
        } else {
            // Text (support simple emoji rendering if needed, but browser handles unicode)
            contentHtml = `<div class="content">${escapeHtml(data.content)}</div>`;
        }

        div.innerHTML = `
            <div class="meta">${escapeHtml(data.sender)} • ${time}</div>
            ${contentHtml}
        `;
        
        chatMessages.appendChild(div);
    }

    function updateOnlineUsers(users) {
        userCount.textContent = users.length;
        onlineUsersList.innerHTML = '';
        
        users.forEach(user => {
            const div = document.createElement('div');
            div.className = 'user-list-item';
            div.innerHTML = `
                <div class="avatar-small">${user.substring(0,1).toUpperCase()}</div>
                <span>${escapeHtml(user)}</span>
            `;
            onlineUsersList.appendChild(div);
        });
    }

    // Utility
    function escapeHtml(text) {
        if (!text) return '';
        return text
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }

    // Emoji Picker
    emojiBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        emojiPicker.classList.toggle('hidden');
    });
    
    document.addEventListener('click', (e) => {
        if (!emojiPicker.contains(e.target) && e.target !== emojiBtn) {
            emojiPicker.classList.add('hidden');
        }
    });

    // Delegate emoji clicks
    emojiPicker.addEventListener('click', (e) => {
        if (e.target.tagName === 'SPAN') {
            messageInput.value += e.target.textContent;
            messageInput.focus();
        }
    });

    // Set weather background based on weather type
    function setWeatherBackground(weatherType) {
        const mainChat = document.querySelector('.main-chat');
        let backgroundColor = '';
        
        // Set appropriate background color based on weather type
        if (weatherType.includes('晴')) {
            backgroundColor = '#FFD700'; // 黄色 - 晴天
        } else if (weatherType.includes('雨')) {
            backgroundColor = '#87CEFA'; // 蓝色 - 下雨
        } else if (weatherType.includes('云')) {
            backgroundColor = '#FFC0CB'; // 粉色 - 多云
        } else if (weatherType.includes('阴')) {
            backgroundColor = '#808080'; // 灰色 - 阴天
        } else {
            // Default background color if no match
            backgroundColor = '#FFD700'; // 黄色 - 默认晴天
        }
        
        // Apply the background color
        mainChat.style.backgroundColor = backgroundColor;
        mainChat.style.backgroundImage = 'none'; // 移除背景图片
    }

    // Global command helper
    window.insertCommand = function(cmd) {
        messageInput.value = cmd;
        messageInput.focus();
    };
});
