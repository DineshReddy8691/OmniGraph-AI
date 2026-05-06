import asyncio, asyncpg, sys

async def main():
    try:
        conn = await asyncpg.connect("postgresql://postgres:Reddy$06@127.0.0.1:5432/postgres")
        dbs = [r["datname"] for r in await conn.fetch("SELECT datname FROM pg_database")]
        if "omnigraph" not in dbs:
            await conn.execute("CREATE DATABASE omnigraph")
            print("OK: created omnigraph database")
        else:
            print("OK: omnigraph database already exists")
        await conn.close()
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr); sys.exit(1)

asyncio.run(main())
