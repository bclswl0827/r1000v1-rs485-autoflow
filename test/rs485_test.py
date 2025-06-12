"""
Script to test RS485 functionality on the recomputer 1000.

To use, connect two RS485 ports together, or use a USB-RS485
converted connected to an RS485 port.  A frame is transmitted on
port1, received and echoed back on port2, and received and verified
on port 1.  If the received frame does not match the transmitted frame

Usage:
    python rs485_test.py <port1> <port2> --length <byte count>


Requires aioserial.

Limitations:
This script can be sensitive to tx/rx timeouts, especially at slower baud rates.


"""

import asyncio
import argparse
import random
import aioserial
import time

COUNT = 10
    
async def receive_frame(ser, timeout=0.2):
    """
    Receive a frame by waiting for quiet time on the bus
    """
    data = b""
    start_time = time.time()
    last_received_time = start_time
    while time.time() - start_time < timeout:
        if ser.in_waiting > 0:
            data += await ser.read_async(ser.in_waiting)  # Clear the buffer
            last_received_time = time.time()
        elif time.time() - last_received_time >= timeout:
            print(time.time(), last_received_time, timeout)
            break
        await asyncio.sleep(0.1)

    return data    

async def async_echo(port, baudrate=115200, timeout=0.1):
    """
    Echo back received data on serial port.
    """
    print("Echo client started")
    p = aioserial.AioSerial(port, baudrate=baudrate, timeout=timeout)
    while 1:
        resp = await receive_frame(p)
        if resp != b"":
            await p.write_async(resp)
            await asyncio.sleep(0.1)


async def async_writer(port, baudrate=115200, timeout=0.1, length=32, echo_task=None):
    """
    Write test string to serial port, wait for it to be echoed back

    Assert that same data is received.
    """
    print("Writer started")

    p = aioserial.AioSerial(port, baudrate=baudrate, timeout=timeout)
    p.flushInput()
    # ensure the listener is ready
    await asyncio.sleep(0.5)

    for i in range(COUNT):
        print(f"{i}/{COUNT} echo {length} bytes", end = " ")
        test_string = bytes([random.randint(0, 255) for i in range(length)])
        await p.write_async(test_string)
        for j in range(5):
            resp = await receive_frame(p, timeout=1)
            if resp!=b"":
                break

        if resp != test_string:
            print(f"FAIL:")
            print(">>", test_string)
            print("<<", resp)
        assert resp == test_string
        print(f"PASS")

    echo_task.cancel()


async def test_async_coroutines(port1, port2, length, baudrate, timeout):
    async with asyncio.TaskGroup() as tg:
        task1 = tg.create_task(async_echo(port2, baudrate=baudrate))
        task2 = tg.create_task(async_writer(port1, baudrate=baudrate, length=length, echo_task=task1, timeout=timeout))


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("port1", type=str)
    parser.add_argument("port2", type=str)
    parser.add_argument("--length", type=int, help="Length of frame to transmit (default=32)", default=32)
    parser.add_argument("--baudrate", type=int, help="Baudrate", default=115200)
    parser.add_argument("--timeout", type=float, help="Tx/Rx timeout", default=0.1)
    
    args = parser.parse_args()
    asyncio.run(test_async_coroutines(**args.__dict__))
