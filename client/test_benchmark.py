import httpx
import asyncio
import time
import os

GATEWAY_URL = "http://localhost:8000"
FILE_SIZE_MB = 1  # 1MB test file to prevent Out of memory during test
TEST_FILENAME = "benchmark_test.dat"
NUM_REQUESTS = 10

async def upload_file(client, filename, content):
    start = time.time()
    try:
        response = await client.post(
            f"{GATEWAY_URL}/api/upload",
            files={"file": (filename, content, "application/octet-stream")},
            timeout=30.0
        )
        latency = time.time() - start
        if response.status_code == 200:
            return latency, True
        else:
            return latency, False
    except Exception as e:
        print(f"Error: {e}")
        return time.time() - start, False

async def download_file(client, filename):
    start = time.time()
    try:
        response = await client.get(f"{GATEWAY_URL}/api/download/{filename}", timeout=30.0)
        latency = time.time() - start
        if response.status_code == 200:
            return latency, True
        else:
            return latency, False
    except:
        return time.time() - start, False


async def run_benchmark():
    print(f"--- Distributed File Storage Benchmark (Extension Criteria) ---")
    print(f"Generating a {FILE_SIZE_MB}MB test file in memory...")
    content = os.urandom(FILE_SIZE_MB * 1024 * 1024)
    
    async with httpx.AsyncClient() as client:
        print(f"\n[1] Starting sequential UPLOAD & REPLICATION test ({NUM_REQUESTS} requests)")
        # This will measure latency of pushing to Gateway AND proxying to 3 Nodes
        upload_latencies = []
        for i in range(NUM_REQUESTS):
            fname = f"{i}_{TEST_FILENAME}"
            lat, success = await upload_file(client, fname, content)
            if success:
                upload_latencies.append(lat)
            print(f"  Upload {i+1}/{NUM_REQUESTS} - {lat:.3f}s {'(Success)' if success else '(Failed)'}")
            
        print(f"\n[2] Starting sequential DOWNLOAD & READ test ({NUM_REQUESTS} requests)")
        # This will measure latency of Gateway fetching from active available nodes
        download_latencies = []
        for i in range(NUM_REQUESTS):
            fname = f"{i}_{TEST_FILENAME}"
            lat, success = await download_file(client, fname)
            if success:
                download_latencies.append(lat)
            print(f"  Download {i+1}/{NUM_REQUESTS} - {lat:.3f}s {'(Success)' if success else '(Failed)'}")

        
        if upload_latencies:
            avg_up = sum(upload_latencies) / len(upload_latencies)
            print(f"\nAverage Upload+Replication Latency: {avg_up:.3f}s")
        if download_latencies:
            avg_down = sum(download_latencies) / len(download_latencies)
            print(f"Average Download/Routing Latency:   {avg_down:.3f}s")
            
if __name__ == "__main__":
    try:
        asyncio.run(run_benchmark())
    except KeyboardInterrupt:
        pass
