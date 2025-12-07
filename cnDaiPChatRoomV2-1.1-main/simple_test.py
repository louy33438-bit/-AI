import websocket
import time

# 测试昵称重复使用功能
def test_nickname_reuse():
    print("测试昵称重复使用功能")
    print("=" * 50)
    
    # 第一个客户端连接
    print("1. 第一个客户端尝试连接...")
    ws1 = websocket.WebSocket()
    try:
        ws1.connect("ws://localhost:8000/ws?nickname=TestUser")
        print("   ✓ 第一个客户端连接成功")
    except Exception as e:
        print(f"   ✗ 第一个客户端连接失败: {e}")
        return False
    
    # 第二个客户端尝试使用相同昵称连接
    print("\n2. 第二个客户端尝试使用相同昵称连接...")
    ws2 = websocket.WebSocket()
    try:
        ws2.connect("ws://localhost:8000/ws?nickname=TestUser")
        print("   ✓ 第二个客户端连接成功，这是正确的（服务器关闭了第一个连接）")
        # 如果连接成功，关闭它
        ws2.close()
    except Exception as e:
        print(f"   ✗ 第二个客户端连接失败，这是错误的: {e}")
        return False
    
    # 关闭第一个客户端
    print("\n3. 关闭第一个客户端...")
    ws1.close()
    print("   ✓ 第一个客户端已关闭")
    
    # 等待一会儿
    time.sleep(2)
    
    # 第三个客户端尝试使用相同昵称连接
    print("\n4. 第三个客户端尝试使用相同昵称连接...")
    ws3 = websocket.WebSocket()
    try:
        ws3.connect("ws://localhost:8000/ws?nickname=TestUser")
        print("   ✓ 第三个客户端连接成功，这是正确的")
        ws3.close()
    except Exception as e:
        print(f"   ✗ 第三个客户端连接失败，这是错误的: {e}")
        return False
    
    print("\n" + "=" * 50)
    print("测试完成！")
    return True

if __name__ == "__main__":
    test_nickname_reuse()
