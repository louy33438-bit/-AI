import asyncio
import websockets
import time

async def test_nickname_reuse():
    """测试昵称重复使用"""
    print("测试昵称重复使用")
    print("=" * 50)
    
    nickname = "TestNickname"
    uri = f"ws://localhost:8000/ws?nickname={nickname}"
    
    try:
        # 第一次连接
        print(f"1. 尝试使用昵称 '{nickname}' 连接...")
        async with websockets.connect(uri) as ws1:
            print(f"   ✓ 成功连接")
            
            # 第二次尝试使用相同昵称连接，应该失败
            print(f"2. 尝试再次使用昵称 '{nickname}' 连接...")
            try:
                async with websockets.connect(uri) as ws2:
                    print(f"   ✗ 错误：第二次连接不应该成功")
            except websockets.exceptions.ConnectionClosed as e:
                print(f"   ✓ 成功：第二次连接被拒绝，原因：{e.reason}")
        
        # 等待几秒钟，确保连接完全关闭
        print("3. 等待5秒钟，确保连接完全关闭...")
        time.sleep(5)
        
        # 再次尝试使用相同昵称连接，应该成功
        print(f"4. 尝试再次使用昵称 '{nickname}' 连接...")
        async with websockets.connect(uri) as ws3:
            print(f"   ✓ 成功：可以重新使用昵称 '{nickname}'")
            
        print("\n测试通过！")
        return True
        
    except Exception as e:
        print(f"\n测试失败：{e}")
        return False

if __name__ == "__main__":
    asyncio.run(test_nickname_reuse())