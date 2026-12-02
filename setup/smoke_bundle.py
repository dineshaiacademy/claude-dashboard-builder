"""Start a bundle on its native host and compare the MCP tool list to its manifest."""

import asyncio
import json
import os
from pathlib import Path
import sys
import tempfile
from zipfile import ZipFile

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def smoke(bundle_path: Path) -> None:
    with tempfile.TemporaryDirectory(prefix="mcpb-smoke-") as directory:
        folder = Path(directory)
        with ZipFile(bundle_path) as bundle:
            manifest = json.loads(bundle.read("manifest.json"))
            if sys.platform not in manifest["compatibility"]["platforms"]:
                raise ValueError(f"{bundle_path.name} does not support {sys.platform}")
            bundle.extractall(folder)
        environment = {key: value for key, value in os.environ.items() if not key.startswith("RDS_")}
        environment["RDS_HOME"] = str(folder / "reports")
        launcher = folder / manifest["server"]["entry_point"]
        params = StdioServerParameters(command=sys.executable, args=["-S", str(launcher)], env=environment)
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as client:
                await client.initialize()
                response = await client.list_tools()
        actual = {tool.name for tool in response.tools}
        expected = {tool["name"] for tool in manifest["tools"]}
        if not expected or actual != expected:
            raise ValueError("The running server's MCP tools differ from the manifest")
        print(f"{bundle_path.name} started and returned all {len(actual)} MCP tools.")


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(smoke(Path(sys.argv[1])), timeout=60))
