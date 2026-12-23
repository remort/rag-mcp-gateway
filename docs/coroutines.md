[Coroutines](#id2)[¶](#coroutines "Link to this heading")
---------------------------------------------------------

**Source code:** [Lib/asyncio/coroutines.py](https://github.com/python/cpython/tree/3.15/Lib/asyncio/coroutines.py)

* * *

[Coroutines](../glossary.html#term-coroutine) declared with the async/await syntax is the preferred way of writing asyncio applications. For example, the following snippet of code prints “hello”, waits 1 second, and then prints “world”:

Copy

\>>> import asyncio

\>>> async def main():
...     print('hello')
...     await asyncio.sleep(1)
...     print('world')

\>>> asyncio.run(main())
hello
world

Note that simply calling a coroutine will not schedule it to be executed:

Copy

\>>> main()
<coroutine object main at 0x1053bb7c8>

To actually run a coroutine, asyncio provides the following mechanisms:

*   The [`asyncio.run()`](asyncio-runner.html#asyncio.run "asyncio.run") function to run the top-level entry point “main()” function (see the above example.)
    
*   Awaiting on a coroutine. The following snippet of code will print “hello” after waiting for 1 second, and then print “world” after waiting for _another_ 2 seconds:
    
    Copy
    
    import asyncio
    import time
    
    async def say\_after(delay, what):
        await asyncio.sleep(delay)
        print(what)
    
    async def main():
        print(f"started at {time.strftime('%X')}")
    
        await say\_after(1, 'hello')
        await say\_after(2, 'world')
    
        print(f"finished at {time.strftime('%X')}")
    
    asyncio.run(main())
    
    Expected output:
    
    Copy
    
    started at 17:13:52
    hello
    world
    finished at 17:13:55
    
*   The [`asyncio.create_task()`](#asyncio.create_task "asyncio.create_task") function to run coroutines concurrently as asyncio [`Tasks`](#asyncio.Task "asyncio.Task").
    
    Let’s modify the above example and run two `say_after` coroutines _concurrently_:
    
    Copy
    
    async def main():
        task1 \= asyncio.create\_task(
            say\_after(1, 'hello'))
    
        task2 \= asyncio.create\_task(
            say\_after(2, 'world'))
    
        print(f"started at {time.strftime('%X')}")
    
        \# Wait until both tasks are completed (should take
        \# around 2 seconds.)
        await task1
        await task2
    
        print(f"finished at {time.strftime('%X')}")
    
    Note that expected output now shows that the snippet runs 1 second faster than before:
    
    Copy
    
    started at 17:14:32
    hello
    world
    finished at 17:14:34
    
*   The [`asyncio.TaskGroup`](#asyncio.TaskGroup "asyncio.TaskGroup") class provides a more modern alternative to [`create_task()`](#asyncio.create_task "asyncio.create_task"). Using this API, the last example becomes:
    
    Copy
    
    async def main():
        async with asyncio.TaskGroup() as tg:
            task1 \= tg.create\_task(
                say\_after(1, 'hello'))
    
            task2 \= tg.create\_task(
                say\_after(2, 'world'))
    
            print(f"started at {time.strftime('%X')}")
    
        \# The await is implicit when the context manager exits.
    
        print(f"finished at {time.strftime('%X')}")
    
    The timing and output should be the same as for the previous version.
    
    Added in version 3.11: [`asyncio.TaskGroup`](#asyncio.TaskGroup "asyncio.TaskGroup").