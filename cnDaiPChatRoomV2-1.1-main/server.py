import os
import json
import socket
import uuid
import sqlite3
import tornado.ioloop
import tornado.web
import tornado.websocket
import tornado.escape
import requests
from openai import AsyncOpenAI

# Store connected users: {nickname: WebSocketHandler}
clients = {}

# SQLite Database Configuration
DB_PATH = os.path.join(os.path.dirname(__file__), "user.db")

# Initialize database
def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    # Create users table if not exists
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS user (
            username TEXT PRIMARY KEY,
            password TEXT NOT NULL
        )
    ''')
    conn.commit()
    conn.close()

# Call database initialization
init_db()

# AI Config
AI_API_KEY = "sk-orxlsmelhexcosqumhchsiabeasxhwkmvcfzqqjakwhqoaqv"
AI_BASE_URL = "https://api.siliconflow.cn/v1"
AI_MODEL = "Qwen/Qwen2.5-7B-Instruct"

# Initialize AsyncOpenAI client
ai_client = AsyncOpenAI(
    api_key=AI_API_KEY,
    base_url=AI_BASE_URL
)

class BaseHandler(tornado.web.RequestHandler):
    def get_current_user(self):
        return self.get_secure_cookie("user")

class MainHandler(BaseHandler):
    def get(self):
        self.render("index.html")

class ConfigHandler(BaseHandler):
    def get(self):
        # Load config and return it
        try:
            with open("config.json", "r", encoding="utf-8") as f:
                config = json.load(f)
            
            # Dynamically add LAN IP
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                s.connect(("8.8.8.8", 80))
                ip = s.getsockname()[0]
                s.close()
                
                # Check if already in config to avoid duplicates (simple check)
                has_ip = any(ip in srv["address"] for srv in config.get("servers", []))
                if not has_ip:
                    config["servers"].append({
                        "name": f"局域网 ({ip})",
                        "address": f"ws://{ip}:8000/ws"
                    })
            except:
                pass

            self.write(config)
        except Exception as e:
            self.write({"servers": []})

class MusicProxyHandler(BaseHandler):
    def set_default_headers(self):
        # Set default CORS headers for all methods
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.set_header("Access-Control-Allow-Headers", "Origin, Content-Type, Accept")
    
    def options(self):
        # Handle OPTIONS request for CORS preflight
        self.set_status(204)
        self.finish()
    
    def get(self):
        # Get the original music URL from the query parameter
        original_url = self.get_argument('url', '')
        if not original_url:
            self.set_status(400)
            self.write({"error": "Missing URL parameter"})
            self.finish()
            return
        
        try:
            print(f"Music proxy request for URL: {original_url}")
            
            # Forward the request to the original URL with improved headers to bypass anti-leech
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
                'Referer': 'https://www.kuwo.cn/',
                'Origin': 'https://www.kuwo.cn',
                'Accept': '*/*',
                'Accept-Encoding': 'identity'
            }
            
            # Add timeout to prevent hanging requests
            response = requests.get(original_url, headers=headers, stream=True, timeout=10)
            
            print(f"Proxy received response status: {response.status_code}")
            print(f"Proxy received content type: {response.headers.get('Content-Type')}")
            
            # Forward the status code and content type
            self.set_status(response.status_code)
            self.set_header("Content-Type", response.headers.get("Content-Type", "audio/mpeg"))
            
            # Forward all other headers except Transfer-Encoding
            for key, value in response.headers.items():
                if key.lower() not in ['transfer-encoding', 'connection', 'content-length']:
                    self.set_header(key, value)
            
            # Stream the response content
            for chunk in response.iter_content(chunk_size=8192):
                if chunk:
                    self.write(chunk)
                    self.flush()
            
        except requests.exceptions.Timeout:
            print("Proxy request timed out")
            self.set_status(504)
            self.write({"error": "Request timed out"})
            self.finish()
        except requests.exceptions.RequestException as e:
            print(f"Proxy request exception: {str(e)}")
            self.set_status(500)
            self.write({"error": f"Request error: {str(e)}"})
            self.finish()
        except Exception as e:
            print(f"Proxy unexpected exception: {str(e)}")
            self.set_status(500)
            self.write({"error": f"Server error: {str(e)}"})
            self.finish()
        else:
            self.finish()
            print("Proxy request completed successfully")

class RegisterHandler(BaseHandler):
    def set_default_headers(self):
        # Set CORS headers
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.set_header("Access-Control-Allow-Headers", "Content-Type")
    
    def options(self):
        # Handle OPTIONS request for CORS preflight
        self.set_status(204)
        self.finish()
    
    def post(self):
        try:
            # Parse request body
            data = tornado.escape.json_decode(self.request.body)
            username = data.get('username', '').strip()
            password = data.get('password', '').strip()
            
            # Validate input
            if not username or not password:
                self.set_status(400)
                self.write({"success": False, "message": "用户名和密码不能为空"})
                return
            
            if len(password) < 6:
                self.set_status(400)
                self.write({"success": False, "message": "密码长度至少为6个字符"})
                return
            
            # Check if user already exists
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute("SELECT username FROM user WHERE username = ?", (username,))
            existing_user = cursor.fetchone()
            
            if existing_user:
                conn.close()
                self.set_status(400)
                self.write({"success": False, "message": "用户名已存在"})
                return
            
            # Insert new user
            cursor.execute("INSERT INTO user (username, password) VALUES (?, ?)", (username, password))
            conn.commit()
            conn.close()
            
            self.write({"success": True, "message": "注册成功"})
            
        except Exception as e:
            print(f"Registration error: {e}")
            self.set_status(500)
            self.write({"success": False, "message": "注册失败，请稍后重试"})

class LoginHandler(BaseHandler):
    def set_default_headers(self):
        # Set CORS headers
        self.set_header("Access-Control-Allow-Origin", "*")
        self.set_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.set_header("Access-Control-Allow-Headers", "Content-Type")
    
    def options(self):
        # Handle OPTIONS request for CORS preflight
        self.set_status(204)
        self.finish()
    
    def post(self):
        try:
            # Parse request body
            data = tornado.escape.json_decode(self.request.body)
            username = data.get('username', '').strip()
            password = data.get('password', '').strip()
            
            # Validate input
            if not username or not password:
                self.set_status(400)
                self.write({"success": False, "message": "用户名和密码不能为空"})
                return
            
            # Check if user exists and password matches
            conn = sqlite3.connect(DB_PATH)
            cursor = conn.cursor()
            cursor.execute("SELECT password FROM user WHERE username = ?", (username,))
            user = cursor.fetchone()
            conn.close()
            
            if not user or user[0] != password:
                self.set_status(401)
                self.write({"success": False, "message": "用户名或密码错误"})
                return
            
            self.write({"success": True, "message": "登录成功"})
            
        except Exception as e:
            print(f"Login error: {e}")
            self.set_status(500)
            self.write({"success": False, "message": "登录失败，请稍后重试"})

class ChatWebSocket(tornado.websocket.WebSocketHandler):
    def check_origin(self, origin):
        return True

    def open(self):
        self.nickname = self.get_argument("nickname", None)
        self.last_ping = tornado.ioloop.IOLoop.current().time()
        if not self.nickname:
            self.close(code=1008, reason="Nickname required")
            return
        
        # Check if nickname is already in use
        if self.nickname in clients:
            # Get the existing client
            existing_client = clients[self.nickname]
            
            try:
                # Close the existing connection
                if existing_client.ws_connection and not existing_client.ws_connection.stream.closed():
                    print(f"Closing existing connection for nickname: {self.nickname}")
                    existing_client.close(code=1008, reason="New connection with same nickname")
                # Replace the client in the dictionary
                print(f"Replacing client for nickname: {self.nickname}")
            except Exception as e:
                print(f"Error handling duplicate nickname {self.nickname}: {e}")
        
        # Add this client to the clients dictionary
        clients[self.nickname] = self
        print(f"User connected: {self.nickname}")
        
        # Start heartbeat timer
        self.heartbeat_callback = tornado.ioloop.PeriodicCallback(self.send_ping, 30000)  # 30 seconds
        self.heartbeat_callback.start()
        
        # Broadcast join message
        self.broadcast({
            "type": "system",
            "content": f"{self.nickname} 加入了聊天室",
            "online_users": list(clients.keys())
        })
    
    def broadcast(self, message_dict):
        for nickname, client in clients.items():
            try:
                client.write_message(json.dumps(message_dict))
            except:
                print(f"Error sending to {nickname}")

    def send_ping(self):
        # Send ping to client
        try:
            self.ping(b"ping")
            # Check if we got a pong response in the last 60 seconds
            if tornado.ioloop.IOLoop.current().time() - self.last_ping > 60:
                print(f"Client {self.nickname} timed out, closing connection.")
                self.close(code=1008, reason="Connection timeout")
        except:
            # If we can't send ping, client is probably gone
            print(f"Failed to send ping to {self.nickname}, closing connection.")
            self.close(code=1008, reason="Connection lost")

    def on_pong(self, data):
        # Update last ping time when we receive a pong
        self.last_ping = tornado.ioloop.IOLoop.current().time()


    def on_message(self, message):
        try:
            data = json.loads(message)
            msg_type = data.get("type", "text")
            content = data.get("content", "")
            
            if content.startswith("@AI"):
                # 处理统一AI指令入口
                # 首先广播用户的请求
                user_msg = {
                    "type": "text",
                    "sender": self.nickname,
                    "content": content,
                    "timestamp": data.get("timestamp")
                }
                self.broadcast(user_msg)
                
                # 解析AI指令
                ai_query = content.replace("@AI", "").strip()
                if not ai_query:
                    error_response = {
                        "type": "text",
                        "sender": "系统",
                        "content": "请输入具体的指令，例如：@AI 天气 北京",
                        "timestamp": data.get("timestamp")
                    }
                    self.broadcast(error_response)
                    return
                
                # 解析用户意图
                intent_result = parse_ai_command(ai_query)
                intent = intent_result["intent"]
                params = intent_result["params"]
                
                # 根据意图调用对应的功能模块
                try:
                    if intent == "weather":
                        # 查询天气
                        location = params.get("location", "成都")
                        weather_data = get_weather_info(location)
                        response = {
                            "type": "weather",
                            "sender": "AI助手",
                            "content": weather_data["content"],
                            "weather_info": weather_data["weather_info"],
                            "timestamp": data.get("timestamp")
                        }
                        self.broadcast(response)
                    
                    elif intent == "music":
                        # 播放音乐
                        song_name = params.get("song_name")
                        music_data = get_music_info(song_name)
                        response = {
                            "type": "music",
                            "sender": "AI助手",
                            "content": music_data["content"],
                            "music_info": music_data["music_info"],
                            "timestamp": data.get("timestamp")
                        }
                        self.broadcast(response)
                    
                    elif intent == "news":
                        # 查询新闻
                        news_data = get_news_info()
                        response = {
                            "type": "news",
                            "sender": "AI助手",
                            "content": news_data["content"],
                            "news_info": news_data["news_info"],
                            "timestamp": data.get("timestamp")
                        }
                        self.broadcast(response)
                    
                    elif intent == "movie":
                        # 播放电影
                        movie_url = params.get("url")
                        if not movie_url:
                            error_response = {
                                "type": "text",
                                "sender": "系统",
                                "content": "请提供电影URL，例如：@AI 电影 http://example.com/movie.mp4",
                                "timestamp": data.get("timestamp")
                            }
                            self.broadcast(error_response)
                            return
                        
                        # 电影播放响应
                        content = f"🎬 为您播放电影：{movie_url}"
                        response = {
                            "type": "movie",
                            "sender": "AI助手",
                            "content": movie_url,
                            "raw_content": content,
                            "movie_info": {
                                "url": movie_url
                            },
                            "timestamp": data.get("timestamp")
                        }
                        self.broadcast(response)
                    
                    elif intent == "report":
                        # 数据报表查询
                        report_type = params.get("report_type", "活跃度")
                        chart_type = params.get("chart_type", "饼图")
                        time_range = params.get("time_range", "本周")
                        
                        report_data = generate_report(report_type, chart_type, time_range)
                        response = {
                            "type": "report",
                            "sender": "AI助手",
                            "content": report_data["content"],
                            "report_info": report_data["report_info"],
                            "timestamp": data.get("timestamp")
                        }
                        self.broadcast(response)
                    
                    else:
                        # 未知意图，转发给AI聊天
                        # Generate a unique ID for this AI response session
                        response_id = str(uuid.uuid4())
                        
                        # Send initial "AI thinking" placeholder
                        init_response = {
                            "type": "ai_chat",
                            "sender": "AI助手",
                            "content": ai_query, # Pass original query to display context if needed
                            "id": response_id,
                            "timestamp": data.get("timestamp")
                        }
                        self.broadcast(init_response)

                        # Spawn async task to stream AI response
                        tornado.ioloop.IOLoop.current().spawn_callback(
                            self.stream_ai_response, ai_query, response_id
                        )
                
                except Exception as e:
                    print(f"AI Command Error: {e}")
                    error_response = {
                        "type": "text",
                        "sender": "系统",
                        "content": "执行指令失败，请稍后重试",
                        "timestamp": data.get("timestamp")
                    }
                    self.broadcast(error_response)
                
                return
                
            # 处理原有命令
            elif content.startswith("@电影 "):
                # Format: @电影 https://example.com/video.mp4
                url = content.split(" ", 1)[1]
                response = {
                    "type": "movie",
                    "sender": self.nickname,
                    "content": url,
                    "raw_content": content,
                    "timestamp": data.get("timestamp")
                }
            elif content.startswith("@天气 "):
                # Handle weather command
                # First broadcast the user's request
                user_msg = {
                    "type": "text",
                    "sender": self.nickname,
                    "content": content,
                    "timestamp": data.get("timestamp")
                }
                self.broadcast(user_msg)
                
                # Call weather API
                try:
                    # Parse location from command: @天气 [location]
                    location = content.split(" ", 1)[1]
                    weather_data = get_weather_info(location)
                    # Send weather response with "天气" as sender
                    weather_response = {
                        "type": "weather",
                        "sender": "天气",
                        "content": weather_data["content"],
                        "weather_info": weather_data["weather_info"],
                        "timestamp": data.get("timestamp")
                    }
                    self.broadcast(weather_response)
                except Exception as e:
                    error_response = {
                        "type": "text",
                        "sender": "系统",
                        "content": "获取天气信息失败，请稍后重试",
                        "timestamp": data.get("timestamp")
                    }
                    self.broadcast(error_response)
                return
            elif content.startswith("@天气"):
                # Handle weather command without location: @天气
                # First broadcast the user's request
                user_msg = {
                    "type": "text",
                    "sender": self.nickname,
                    "content": content,
                    "timestamp": data.get("timestamp")
                }
                self.broadcast(user_msg)
                
                # Call weather API with default location
                try:
                    location = "成都"
                    weather_data = get_weather_info(location)
                    # Send weather response with "天气" as sender
                    weather_response = {
                        "type": "weather",
                        "sender": "天气",
                        "content": weather_data["content"],
                        "weather_info": weather_data["weather_info"],
                        "timestamp": data.get("timestamp")
                    }
                    self.broadcast(weather_response)
                except Exception as e:
                    error_response = {
                        "type": "text",
                        "sender": "系统",
                        "content": "获取天气信息失败，请稍后重试",
                        "timestamp": data.get("timestamp")
                    }
                    self.broadcast(error_response)
                return
            elif content.startswith("@新闻 "):
                # Handle news command
                # First broadcast the user's request
                user_msg = {
                    "type": "text",
                    "sender": self.nickname,
                    "content": content,
                    "timestamp": data.get("timestamp")
                }
                self.broadcast(user_msg)
                
                # Call news API
                try:
                    news_data = get_news_info()
                    # Send news response with "新闻" as sender
                    news_response = {
                        "type": "news",
                        "sender": "新闻",
                        "content": news_data["content"],
                        "news_info": news_data["news_info"],
                        "timestamp": data.get("timestamp")
                    }
                    self.broadcast(news_response)
                except Exception as e:
                    print(f"News API Error: {e}")
                    error_response = {
                        "type": "text",
                        "sender": "系统",
                        "content": "获取新闻信息失败，请稍后重试",
                        "timestamp": data.get("timestamp")
                    }
                    self.broadcast(error_response)
                return
            elif content.startswith("@新闻"):
                # Handle news command without parameters: @新闻
                # First broadcast the user's request
                user_msg = {
                    "type": "text",
                    "sender": self.nickname,
                    "content": content,
                    "timestamp": data.get("timestamp")
                }
                self.broadcast(user_msg)
                
                # Call news API
                try:
                    news_data = get_news_info()
                    # Send news response with "新闻" as sender
                    news_response = {
                        "type": "news",
                        "sender": "新闻",
                        "content": news_data["content"],
                        "news_info": news_data["news_info"],
                        "timestamp": data.get("timestamp")
                    }
                    self.broadcast(news_response)
                except Exception as e:
                    print(f"News API Error: {e}")
                    error_response = {
                        "type": "text",
                        "sender": "系统",
                        "content": "获取新闻信息失败，请稍后重试",
                        "timestamp": data.get("timestamp")
                    }
                    self.broadcast(error_response)
                return
            elif content.startswith("@音乐 "):
                # Handle music command
                # First broadcast the user's request
                user_msg = {
                    "type": "text",
                    "sender": self.nickname,
                    "content": content,
                    "timestamp": data.get("timestamp")
                }
                self.broadcast(user_msg)
                
                # Call music API
                try:
                    # Parse song name from command: @音乐 [song_name]
                    song_name = content.split(" ", 1)[1]
                    music_data = get_music_info(song_name)
                    # Send music response with "音乐" as sender
                    music_response = {
                        "type": "music",
                        "sender": "音乐",
                        "content": music_data["content"],
                        "music_info": music_data["music_info"],
                        "timestamp": data.get("timestamp")
                    }
                    self.broadcast(music_response)
                except Exception as e:
                    print(f"Music API Error: {e}")
                    error_response = {
                        "type": "text",
                        "sender": "系统",
                        "content": "获取音乐信息失败，请稍后重试",
                        "timestamp": data.get("timestamp")
                    }
                    self.broadcast(error_response)
                return
            elif content.startswith("@音乐"):
                # Handle music command without song name: @音乐
                # First broadcast the user's request
                user_msg = {
                    "type": "text",
                    "sender": self.nickname,
                    "content": content,
                    "timestamp": data.get("timestamp")
                }
                self.broadcast(user_msg)
                
                # Call music API with default song
                try:
                    song_name = None
                    music_data = get_music_info(song_name)
                    # Send music response with "音乐" as sender
                    music_response = {
                        "type": "music",
                        "sender": "音乐",
                        "content": music_data["content"],
                        "music_info": music_data["music_info"],
                        "timestamp": data.get("timestamp")
                    }
                    self.broadcast(music_response)
                except Exception as e:
                    print(f"Music API Error: {e}")
                    error_response = {
                        "type": "text",
                        "sender": "系统",
                        "content": "获取音乐信息失败，请稍后重试",
                        "timestamp": data.get("timestamp")
                    }
                    self.broadcast(error_response)
                return
            elif content.startswith("@AI") or content.startswith("@川小农"):
                # Format: @AI hello or @川小农 hello
                # Broadcast user's message first so everyone sees the question
                user_msg = {
                    "type": "text",
                    "sender": self.nickname,
                    "content": content,
                    "timestamp": data.get("timestamp")
                }
                self.broadcast(user_msg)

                # Prepare for AI response
                user_query = content.replace("@AI", "").replace("@川小农", "").strip()
                if not user_query:
                    user_query = "你好"

                # Generate a unique ID for this AI response session
                response_id = str(uuid.uuid4())
                
                # Send initial "AI thinking" placeholder
                init_response = {
                    "type": "ai_chat",
                    "sender": "川小农",
                    "content": user_query, # Pass original query to display context if needed
                    "id": response_id,
                    "timestamp": data.get("timestamp")
                }
                self.broadcast(init_response)

                # Spawn async task to stream AI response
                tornado.ioloop.IOLoop.current().spawn_callback(
                    self.stream_ai_response, user_query, response_id
                )
                return
            else:
                # 普通文本消息
                response = {
                    "type": "text",
                    "sender": self.nickname,
                    "content": content,
                    "timestamp": data.get("timestamp")
                }
                
            # 广播消息给所有客户端
            self.broadcast(response)
            
        except json.JSONDecodeError:
            # 如果不是JSON格式的消息，可能是测试或其他用途
            print(f"Received non-JSON message: {message}")
        except Exception as e:
            print(f"Error handling message: {e}")
            import traceback
            traceback.print_exc()
    
    async def stream_ai_response(self, user_query, response_id):
        try:
            # Send streaming response to UI as chunks come in
            import json
            client = AsyncOpenAI(api_key=config["openai_api_key"])
            response = await client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "你是川农小助手川小农，是四川农业大学的智能助手。请使用简洁友好的语言回答用户问题。"},
                    {"role": "user", "content": user_query}
                ],
                stream=True
            )
            
            full_response = ""
            async for chunk in response:
                if chunk.choices[0].delta.content is not None:
                    chunk_content = chunk.choices[0].delta.content
                    full_response += chunk_content
                    
                    # Create update message with chunk
                    update_msg = {
                        "type": "ai_stream_update",
                        "id": response_id,
                        "content": chunk_content,
                        "timestamp": tornado.ioloop.IOLoop.current().time()
                    }
                    self.broadcast(update_msg)
            
            # Optional: Send completion message if needed, or just stop
            
        except Exception as e:
            print(f"AI Error: {e}")
            # Send error message to UI
            error_msg = {
                "type": "ai_stream_update",
                "id": response_id,
                "content": "\n[系统错误: AI连接失败]",
                "timestamp": tornado.ioloop.IOLoop.current().time()
            }
            self.broadcast(error_msg)
    


# AI指令处理模块
# 解析用户意图并调用对应的功能模块
def parse_ai_command(query):
    query_lower = query.lower().strip()
    
    # 意图分类：查询天气
    if any(keyword in query_lower for keyword in ['天气', '气温', '预报']):
        # 提取地点
        location = "成都"  # 默认地点
        
        # 移除天气相关关键词
        location_part = query_lower
        for keyword in ['天气', '气温', '预报']:
            location_part = location_part.replace(keyword, '').strip()
        
        if location_part:
            location = location_part
        
        return {
            "intent": "weather",
            "params": {"location": location}
        }
    
    # 意图分类：播放音乐
    if any(keyword in query_lower for keyword in ['音乐', '播放音乐', '来一首', '想听']):
        # 提取可能的歌曲名称
        song_name = None
        if '音乐' in query_lower:
            song_name = query_lower.replace('音乐', '').strip()
        elif '播放' in query_lower:
            song_name = query_lower.replace('播放', '').strip()
        elif '来一首' in query_lower:
            song_name = query_lower.replace('来一首', '').strip()
        elif '想听' in query_lower:
            song_name = query_lower.replace('想听', '').strip()
        
        return {
            "intent": "music",
            "params": {"song_name": song_name}
        }
    
    # 意图分类：播放电影
    elif any(keyword in query_lower for keyword in ['电影', '播放电影', '看电影']):
        # 提取电影URL或名称
        movie_url = None
        if 'url' in query_lower or 'http' in query_lower:
            # 尝试提取URL
            import re
            url_pattern = r'https?://\S+'
            match = re.search(url_pattern, query)
            if match:
                movie_url = match.group(0)
        
        return {
            "intent": "movie",
            "params": {"url": movie_url}
        }
    
    # 意图分类：查询新闻
    elif any(keyword in query_lower for keyword in ['新闻', '热点', '资讯']):
        return {
            "intent": "news",
            "params": {}
        }
    
    # 意图分类：数据报表查询
    elif any(keyword in query_lower for keyword in ['报表', '图表', '饼图', '柱状图', '活跃度']):
        report_type = "活跃度"
        chart_type = "饼图"
        time_range = "本周"
        
        if '活跃度' in query_lower:
            report_type = "活跃度"
        if '饼图' in query_lower:
            chart_type = "饼图"
        if '柱状图' in query_lower:
            chart_type = "柱状图"
        if '本周' in query_lower:
            time_range = "本周"
        if '上周' in query_lower:
            time_range = "上周"
        if '本月' in query_lower:
            time_range = "本月"
        
        return {
            "intent": "report",
            "params": {
                "report_type": report_type,
                "chart_type": chart_type,
                "time_range": time_range
            }
        }
    
    # 默认意图：未知
    return {
        "intent": "unknown",
        "params": {}
    }

# 数据报表生成函数
def generate_report(report_type, chart_type, time_range):
    # 这里是模拟数据，实际项目中应该从数据库查询
    if report_type == "活跃度":
        # 模拟本周用户活跃度数据
        data = {
            "labels": ["周一", "周二", "周三", "周四", "周五", "周六", "周日"],
            "data": [120, 200, 150, 80, 70, 110, 130]
        }
        
        content = f"📊 {time_range}用户活跃度{chart_type}：\n"
        for i, label in enumerate(data["labels"]):
            content += f"{label}: {data['data'][i]}人\n"
        
        return {
            "content": content,
            "report_info": {
                "report_type": report_type,
                "chart_type": chart_type,
                "time_range": time_range,
                "data": data
            }
        }
    
    return {
        "content": "📊 抱歉，暂不支持该类型的报表",
        "report_info": {
            "report_type": report_type,
            "chart_type": chart_type,
            "time_range": time_range,
            "data": {}
        }
    }

    def on_message(self, message):
        try:
            data = json.loads(message)
            msg_type = data.get("type", "text")
            content = data.get("content", "")
            
            if content.startswith("@AI"):
                # 处理统一AI指令入口
                # 首先广播用户的请求
                user_msg = {
                    "type": "text",
                    "sender": self.nickname,
                    "content": content,
                    "timestamp": data.get("timestamp")
                }
                self.broadcast(user_msg)
                
                # 解析AI指令
                ai_query = content.replace("@AI", "").strip()
                if not ai_query:
                    error_response = {
                        "type": "text",
                        "sender": "系统",
                        "content": "请输入具体的指令，例如：@AI 天气 北京",
                        "timestamp": data.get("timestamp")
                    }
                    self.broadcast(error_response)
                    return
                
                # 解析用户意图
                intent_result = parse_ai_command(ai_query)
                intent = intent_result["intent"]
                params = intent_result["params"]
                
                # 根据意图调用对应的功能模块
                try:
                    if intent == "weather":
                        # 查询天气
                        location = params.get("location", "成都")
                        weather_data = get_weather_info(location)
                        response = {
                            "type": "weather",
                            "sender": "AI助手",
                            "content": weather_data["content"],
                            "weather_info": weather_data["weather_info"],
                            "timestamp": data.get("timestamp")
                        }
                        self.broadcast(response)
                    
                    elif intent == "music":
                        # 播放音乐
                        song_name = params.get("song_name")
                        music_data = get_music_info(song_name)
                        response = {
                            "type": "music",
                            "sender": "AI助手",
                            "content": music_data["content"],
                            "music_info": music_data["music_info"],
                            "timestamp": data.get("timestamp")
                        }
                        self.broadcast(response)
                    
                    elif intent == "news":
                        # 查询新闻
                        news_data = get_news_info()
                        response = {
                            "type": "news",
                            "sender": "AI助手",
                            "content": news_data["content"],
                            "news_info": news_data["news_info"],
                            "timestamp": data.get("timestamp")
                        }
                        self.broadcast(response)
                    
                    elif intent == "movie":
                        # 播放电影
                        movie_url = params.get("url")
                        if not movie_url:
                            error_response = {
                                "type": "text",
                                "sender": "系统",
                                "content": "请提供电影URL，例如：@AI 电影 http://example.com/movie.mp4",
                                "timestamp": data.get("timestamp")
                            }
                            self.broadcast(error_response)
                            return
                        
                        # 电影播放响应
                        content = f"🎬 为您播放电影：{movie_url}"
                        response = {
                            "type": "movie",
                            "sender": "AI助手",
                            "content": movie_url,
                            "raw_content": content,
                            "movie_info": {
                                "url": movie_url
                            },
                            "timestamp": data.get("timestamp")
                        }
                        self.broadcast(response)
                    
                    elif intent == "report":
                        # 数据报表查询
                        report_type = params.get("report_type", "活跃度")
                        chart_type = params.get("chart_type", "饼图")
                        time_range = params.get("time_range", "本周")
                        
                        report_data = generate_report(report_type, chart_type, time_range)
                        response = {
                            "type": "report",
                            "sender": "AI助手",
                            "content": report_data["content"],
                            "report_info": report_data["report_info"],
                            "timestamp": data.get("timestamp")
                        }
                        self.broadcast(response)
                    
                    else:
                        # 未知意图，转发给AI聊天
                        # Generate a unique ID for this AI response session
                        response_id = str(uuid.uuid4())
                        
                        # Send initial "AI thinking" placeholder
                        init_response = {
                            "type": "ai_chat",
                            "sender": "AI助手",
                            "content": ai_query, # Pass original query to display context if needed
                            "id": response_id,
                            "timestamp": data.get("timestamp")
                        }
                        self.broadcast(init_response)

                        # Spawn async task to stream AI response
                        tornado.ioloop.IOLoop.current().spawn_callback(
                            self.stream_ai_response, ai_query, response_id
                        )
                
                except Exception as e:
                    print(f"AI Command Error: {e}")
                    error_response = {
                        "type": "text",
                        "sender": "系统",
                        "content": "执行指令失败，请稍后重试",
                        "timestamp": data.get("timestamp")
                    }
                    self.broadcast(error_response)
                
                return
                
            # 处理原有命令
            elif content.startswith("@电影 "):
                # Format: @电影 https://example.com/video.mp4
                url = content.split(" ", 1)[1]
                response = {
                    "type": "movie",
                    "sender": self.nickname,
                    "content": url,
                    "raw_content": content,
                    "timestamp": data.get("timestamp")
                }
            elif content.startswith("@天气"):
                # Handle weather command
                # First broadcast the user's request
                user_msg = {
                    "type": "text",
                    "sender": self.nickname,
                    "content": content,
                    "timestamp": data.get("timestamp")
                }
                self.broadcast(user_msg)
                
                # Call weather API
                try:
                    # Parse location from command: @天气 [location]
                    location = content.split(" ", 1)[1] if " " in content else "成都"
                    weather_data = get_weather_info(location)
                    # Send weather response with "天气" as sender
                    weather_response = {
                        "type": "weather",
                        "sender": "天气",
                        "content": weather_data["content"],
                        "weather_info": weather_data["weather_info"],
                        "timestamp": data.get("timestamp")
                    }
                    self.broadcast(weather_response)
                except Exception as e:
                    error_response = {
                        "type": "text",
                        "sender": "系统",
                        "content": "获取天气信息失败，请稍后重试",
                        "timestamp": data.get("timestamp")
                    }
                    self.broadcast(error_response)
                return
            elif content.startswith("@新闻"):
                # Handle news command
                # First broadcast the user's request
                user_msg = {
                    "type": "text",
                    "sender": self.nickname,
                    "content": content,
                    "timestamp": data.get("timestamp")
                }
                self.broadcast(user_msg)
                
                # Call news API
                try:
                    news_data = get_news_info()
                    # Send news response with "新闻" as sender
                    news_response = {
                        "type": "news",
                        "sender": "新闻",
                        "content": news_data["content"],
                        "news_info": news_data["news_info"],
                        "timestamp": data.get("timestamp")
                    }
                    self.broadcast(news_response)
                except Exception as e:
                    print(f"News API Error: {e}")
                    error_response = {
                        "type": "text",
                        "sender": "系统",
                        "content": "获取新闻信息失败，请稍后重试",
                        "timestamp": data.get("timestamp")
                    }
                    self.broadcast(error_response)
                return
            elif content.startswith("@音乐"):
                # Handle music command
                # First broadcast the user's request
                user_msg = {
                    "type": "text",
                    "sender": self.nickname,
                    "content": content,
                    "timestamp": data.get("timestamp")
                }
                self.broadcast(user_msg)
                
                # Call music API
                try:
                    # Parse song name from command: @音乐 [song_name]
                    song_name = content.split(" ", 1)[1] if " " in content else None
                    music_data = get_music_info(song_name)
                    # Send music response with "音乐" as sender
                    music_response = {
                        "type": "music",
                        "sender": "音乐",
                        "content": music_data["content"],
                        "music_info": music_data["music_info"],
                        "timestamp": data.get("timestamp")
                    }
                    self.broadcast(music_response)
                except Exception as e:
                    print(f"Music API Error: {e}")
                    error_response = {
                        "type": "text",
                        "sender": "系统",
                        "content": "获取音乐信息失败，请稍后重试",
                        "timestamp": data.get("timestamp")
                    }
                    self.broadcast(error_response)
                return
            elif content.startswith("@AI") or content.startswith("@川小农"):
                # Format: @AI hello or @川小农 hello
                # Broadcast user's message first so everyone sees the question
                user_msg = {
                    "type": "text",
                    "sender": self.nickname,
                    "content": content,
                    "timestamp": data.get("timestamp")
                }
                self.broadcast(user_msg)

                # Prepare for AI response
                user_query = content.replace("@AI", "").replace("@川小农", "").strip()
                if not user_query:
                    user_query = "你好"

                # Generate a unique ID for this AI response session
                response_id = str(uuid.uuid4())
                
                # Send initial "AI thinking" placeholder
                init_response = {
                    "type": "ai_chat",
                    "sender": "川小农",
                    "content": user_query, # Pass original query to display context if needed
                    "id": response_id,
                    "timestamp": data.get("timestamp")
                }
                self.broadcast(init_response)

                # Spawn async task to stream AI response
                tornado.ioloop.IOLoop.current().spawn_callback(
                    self.stream_ai_response, user_query, response_id
                )
                return # Return here to avoid double broadcasting

            else:
                response = {
                    "type": "text",
                    "sender": self.nickname,
                    "content": content,
                    "timestamp": data.get("timestamp")
                }
            
            self.broadcast(response)
            
        except Exception as e:
            print(f"Error handling message: {e}")

    async def stream_ai_response(self, query, response_id):
        try:
            stream = await ai_client.chat.completions.create(
                model=AI_MODEL,
                messages=[
                    {"role": "system", "content": """角色：你是一名计算机科学与技术专业的方案编写助手
功能：
1、你可以接收用户输入的信息或关键字，通过信息或关键字，你可以分析生成与之有关的10个文案主题，以供用户选择。主题列表形式如下：
[1]xxxxxxx
[2]uuuuuuuuu
……
2、你需要提示用户选择主题编号，并通过该主题编号对应的主题内容，生成两种风格的大纲，大纲需要包含一级、二级标题，风格如下：
风格一：专业风
风格二：学生风
3、你需要提示用户选择风格，并按风格生成与之对应的详细内容。"""},
                    {"role": "user", "content": query}
                ],
                stream=True
            )

            async for chunk in stream:
                if chunk.choices[0].delta.content is not None:
                    content = chunk.choices[0].delta.content
                    # Broadcast chunk to all clients
                    update_msg = {
                        "type": "ai_stream_update",
                        "id": response_id,
                        "content": content
                    }
                    self.broadcast(update_msg)
            
            # Optional: Send completion message if needed, or just stop
            
        except Exception as e:
            print(f"AI Error: {e}")
            # Send error message to UI
            error_msg = {
                "type": "ai_stream_update",
                "id": response_id,
                "content": "\n[系统错误: AI连接失败]"
            }
            self.broadcast(error_msg)

    def on_close(self):
        # Stop heartbeat timer
        if hasattr(self, 'heartbeat_callback'):
            self.heartbeat_callback.stop()
            
        # Only remove from clients if THIS specific connection is the one registered
        if hasattr(self, 'nickname') and self.nickname in clients:
            if clients[self.nickname] == self:
                del clients[self.nickname]
                print(f"User disconnected: {self.nickname}")
                self.broadcast({
                    "type": "system",
                    "content": f"{self.nickname} 离开了聊天室",
                    "online_users": list(clients.keys())
                })
            else:
                print(f"Duplicate connection closed for {self.nickname}, keeping original.")



def get_weather_info(location="成都"):
    """Call weather API to get weather information for specified location"""
    api_url = "https://v2.xxapi.cn/api/weatherDetails"
    
    # Set parameters with location and API key
    params = {
        "city": location,
        "key": "f1361d053c12a7a9"
    }
    
    headers = {
        'User-Agent': 'xiaoxiaoapi/1.0.0'
    }
    
    try:
        response = requests.get(api_url, params=params, headers=headers)
        response.raise_for_status()
        data = response.json()
        
        print(f"Weather API Response: {data}")
        
        # Check if response is valid
        if data.get("code") == 200:
            # Handle different response formats
            if isinstance(data.get("data"), dict):
                # Format 1: data is a dict with city and other info
                weather_data = data["data"]
                
                # Extract city name
                city = weather_data.get("city", location)
                
                # Try to get today's weather data from different possible locations
                today_weather = None
                if "data" in weather_data and isinstance(weather_data["data"], list) and len(weather_data["data"]) > 0:
                    today_weather = weather_data["data"][0]
                elif "list" in weather_data and isinstance(weather_data["list"], list) and len(weather_data["list"]) > 0:
                    today_weather = weather_data["list"][0]
                
                if today_weather:
                    # Get basic weather info
                    high_temp = today_weather.get("high_temp", "0")
                    low_temp = today_weather.get("low_temp", "0")
                    weather_from = today_weather.get("weather_from", "未知")
                    weather_to = today_weather.get("weather_to", "未知")
                    
                    # Format content for display
                    content = f"🌤️ {city}天气："
                    content += f"{weather_from}转{weather_to}，"
                    content += f"温度 {low_temp}°C~{high_temp}°C"
                    
                    return {
                        "content": content,
                        "weather_info": {
                            "city": city,
                            "high_temp": high_temp,
                            "low_temp": low_temp,
                            "weather_from": weather_from,
                            "weather_to": weather_to,
                            "current_weather": weather_from
                        }
                    }
                else:
                    # Return basic weather info if detailed data not available
                    return {
                        "content": f"🌤️ {city}天气信息获取成功，但数据格式可能有变化",
                        "weather_info": {
                            "city": city,
                            "high_temp": "0",
                            "low_temp": "0",
                            "weather_from": "未知",
                            "weather_to": "未知",
                            "current_weather": "未知"
                        }
                    }
            elif isinstance(data.get("data"), list) and len(data["data"]) > 0:
                # Format 2: data is a list
                today_weather = data["data"][0]
                city = location
                
                # Format content for display
                content = f"🌤️ {city}天气："
                content += f"温度信息获取成功，但数据格式可能有变化"
                
                return {
                    "content": content,
                    "weather_info": {
                        "city": city,
                        "high_temp": "0",
                        "low_temp": "0",
                        "weather_from": "未知",
                        "weather_to": "未知",
                        "current_weather": "未知"
                    }
                }
        
        # If we reach here, the response format is unexpected
        raise Exception(f"Weather API returned unexpected format: {data.get('msg', 'Unknown error')}")
    
    except requests.exceptions.RequestException as e:
        print(f"Weather API request failed: {e}")
        raise Exception(f"天气API请求失败: {e}")
    except Exception as e:
        print(f"Error processing weather data: {e}")
        raise Exception(f"处理天气数据时出错: {e}")

def get_music_info(song_name=None):
    """Call music API to get music information for specified song name"""
    import random
    
    # Use the specified API endpoint
    api_url = "https://v2.xxapi.cn/api/randomkuwo"
    
    # Set parameters with API key
    params = {
        "key": "f1361d053c12a7a9"
    }
    
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }
    
    print(f"Calling music API: {api_url} with params {params}")
    response = requests.get(api_url, params=params, headers=headers)
    response.raise_for_status()  # Ensure we raise an exception for HTTP errors
    
    data = response.json()
    print(f"Music API response: {data}")
    
    if data.get("code") == 200 and data.get("data"):
        music_data = data["data"]
        
        # Extract music information from API response
        song_name = music_data.get("name", "未知歌曲")
        artist = music_data.get("singer", "未知歌手")
        pic_url = music_data.get("image", "")
        music_url = music_data.get("url", "")
        
        # Log the URL for debugging
        print(f"Music API returned URL: {music_url}")
        
        # Check if the URL is valid
        proxy_url = ""
        if music_url and "404" not in music_url:
            # Create proxy URL for external music
            proxy_url = f"/api/proxy/music?url={music_url}"
        else:
            # Use local test.mp3 as default music when API returns no URL
            print("Using local test.mp3 as fallback")
            proxy_url = "/static/test.mp3"
        
        # Build music_info dictionary
        music_info = {
            "name": song_name,
            "artist": artist,
            "songId": str(random.randint(1000000, 9999999)),  # Generate a random song ID
            "album": song_name,  # Use song name as album since API doesn't provide it
            "picUrl": pic_url,
            "url": proxy_url,
            "lyrics": "暂无歌词"  # API doesn't provide lyrics
        }
        
        # Format content for display
        content = f"🎵 为您播放：{music_info['name']} - {music_info['artist']}"
        
        return {
            "content": content,
            "music_info": music_info
        }
    else:
        error_msg = data.get("msg", "未知错误")
        print(f"Music API error: {error_msg}")
        raise Exception(f"音乐API错误: {error_msg}")

# Function to get news information
def get_news_info():
    # Using baiduhot API
    url = "https://v2.xxapi.cn/api/baiduhot"
    
    try:
        response = requests.get(url)
        response.raise_for_status()
        data = response.json()
        
        # Debug: print the full response
        print(f"News API Response: {data}")
        
        # Check if response is valid
        if data.get("code") == 200:
            if "data" in data and isinstance(data["data"], list):
                # Format the news content
                if len(data["data"]) > 0:
                    content = "📰 今日热点新闻：\n"
                    # Only show top 5 news
                    for i, news in enumerate(data["data"][:5]):
                        title = news.get("title", "未知标题")
                        hot = news.get("hot", "")
                        content += f"{i+1}. {title} {hot}\n"
                    
                    return {
                        "content": content.strip(),
                        "news_info": data["data"]
                    }
                else:
                    return {
                        "content": "📰 今日暂无热点新闻",
                        "news_info": []
                    }
            elif "result" in data and isinstance(data["result"], list):
                # Alternative format
                if len(data["result"]) > 0:
                    content = "📰 今日热点新闻：\n"
                    for i, news in enumerate(data["result"][:5]):
                        title = news.get("title", "未知标题")
                        content += f"{i+1}. {title}\n"
                    
                    return {
                        "content": content.strip(),
                        "news_info": data["result"]
                    }
                else:
                    return {
                        "content": "📰 今日暂无热点新闻",
                        "news_info": []
                    }
        
        # If we reach here, the response format is unexpected
        return {
            "content": "📰 未获取到新闻信息，API返回格式可能有变化",
            "news_info": []
        }
    
    except requests.exceptions.RequestException as e:
        print(f"News API request failed: {e}")
        raise Exception(f"新闻API请求失败: {e}")
    except Exception as e:
        print(f"Error processing news data: {e}")
        raise Exception(f"处理新闻数据时出错: {e}")


def make_app():
    return tornado.web.Application([
        (r"/", MainHandler),
        (r"/api/config", ConfigHandler),
        (r"/api/proxy/music", MusicProxyHandler),
        (r"/api/register", RegisterHandler),
        (r"/api/login", LoginHandler),
        (r"/ws", ChatWebSocket),
    ],
    template_path=os.path.join(os.path.dirname(__file__), "templates"),
    static_path=os.path.join(os.path.dirname(__file__), "static"),
    cookie_secret="__TODO:_GENERATE_YOUR_OWN_RANDOM_VALUE_HERE__",
    debug=True)

if __name__ == "__main__":
    app = make_app()
    print("Server started on http://localhost:8000")
    app.listen(8000, "0.0.0.0")
    tornado.ioloop.IOLoop.current().start()
