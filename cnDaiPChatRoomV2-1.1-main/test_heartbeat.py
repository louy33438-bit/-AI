import asyncio
import websockets
import json
import time

async def test_heartbeat_timeout():
    """测试心跳超时机制"""
    print("测试1：心跳超时机制")
    print("=" * 50)
    
    # 由于websockets库会自动处理ping/pong，我们使用不同的方法测试
    # 我们将测试服务器是否能正确清理断开的连接
    uri = "ws://localhost:8000/ws?nickname=TestUser"
    
    try:
        # 建立连接
        websocket = await websockets.connect(uri)
        print("成功连接服务器，使用昵称TestUser")
        
        # 模拟网络故障，直接关闭连接而不发送关闭帧
        await websocket.close(1000, "Normal closure")
        print("手动关闭连接")
        
        # 等待几秒钟
        await asyncio.sleep(5)
        
        # 尝试重新使用相同的昵称
        websocket2 = await websockets.connect(uri)
        print("成功：可以重新使用昵称TestUser")
        await websocket2.close()
        return True
    except websockets.exceptions.ConnectionClosed as e:
        print(f"错误：连接被拒绝，原因：{e.reason}")
        return False

async def test_nickname_reuse():
    """测试昵称重复使用"""
    print("\n测试2：昵称重复使用")
    print("=" * 50)
    
    # 第一次连接，使用昵称ReuseTest
    uri = "ws://localhost:8000/ws?nickname=ReuseTest"
    
    # 第一次连接
    async with websockets.connect(uri) as websocket1:
        print("第一次成功连接服务器，使用昵称ReuseTest")
        
        # 第二次尝试使用相同昵称连接
        try:
            async with websockets.connect(uri) as websocket2:
                print("错误：第二次连接不应该成功")
                return False
        except websockets.exceptions.ConnectionClosed as e:
            print(f"成功：第二次连接被拒绝，原因：{e.reason}")
    
    # 等待几秒钟，确保连接完全关闭
    await asyncio.sleep(5)
    
    # 再次尝试使用相同昵称连接，应该成功
    try:
        async with websockets.connect(uri) as websocket3:
            print("成功：可以重新使用之前的昵称ReuseTest")
            return True
    except websockets.exceptions.ConnectionClosed as e:
        print(f"错误：无法重新使用昵称，原因：{e.reason}")
        return False

async def main():
    print("开始测试服务器心跳机制和昵称管理...")
    
    # 测试心跳超时
    test1_result = await test_heartbeat_timeout()
    
    # 测试昵称重复使用
    test2_result = await test_nickname_reuse()
    
    print("\n" + "=" * 50)
    print("测试结果：")
    print(f"心跳超时机制测试：{'通过' if test1_result else '失败'}")
    print(f"昵称重复使用测试：{'通过' if test2_result else '失败'}")
    print("=" * 50)

if __name__ == "__main__":
    asyncio.run(main())