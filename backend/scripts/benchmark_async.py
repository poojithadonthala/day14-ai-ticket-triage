import asyncio
import getpass
import statistics
import time

import httpx

BASE = "http://127.0.0.1:8002"
SYNC = "/async/tickets/sync-summary"
ASYNC = "/async/tickets/summary"


async def main():
    username = input("Login username/email: ")
    password = getpass.getpass("Login password: ")

    async with httpx.AsyncClient(base_url=BASE, timeout=30) as client:
        login = await client.post(
            "/token",
            data={"username": username, "password": password},
        )
        login.raise_for_status()
        token = login.json()["access_token"]

        headers = {"Authorization": f"Bearer {token}"}

        async def request(path):
            start = time.perf_counter()
            response = await client.get(path, headers=headers)
            response.raise_for_status()
            return (time.perf_counter() - start) * 1000

        async def benchmark(path, count, concurrency):
            semaphore = asyncio.Semaphore(concurrency)

            async def limited_request():
                async with semaphore:
                    return await request(path)

            start = time.perf_counter()
            latencies = await asyncio.gather(
                *(limited_request() for _ in range(count))
            )
            elapsed = time.perf_counter() - start

            return {
                "avg": statistics.mean(latencies),
                "median": statistics.median(latencies),
                "p95": sorted(latencies)[int(0.95 * (len(latencies) - 1))],
                "total": elapsed,
                "rps": count / elapsed,
            }

        print("\nWarming up endpoints...")
        for path in (SYNC, ASYNC):
            for _ in range(3):
                await request(path)

        print("\n--- SEQUENTIAL TEST: 20 requests each ---")
        for label, path in (("SYNC", SYNC), ("ASYNC", ASYNC)):
            result = await benchmark(path, 20, 1)
            print(
                f"{label}: avg={result['avg']:.2f} ms | "
                f"median={result['median']:.2f} ms | "
                f"p95={result['p95']:.2f} ms"
            )

        print("\n--- CONCURRENT TEST: 50 requests, concurrency 10 ---")
        for label, path in (("SYNC", SYNC), ("ASYNC", ASYNC)):
            result = await benchmark(path, 50, 10)
            print(
                f"{label}: avg={result['avg']:.2f} ms | "
                f"total={result['total']:.2f} s | "
                f"throughput={result['rps']:.2f} req/s"
            )


if __name__ == "__main__":
    asyncio.run(main())
