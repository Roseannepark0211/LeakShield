"""Local proxy chain server: forwards traffic through upstream proxy."""

import asyncio
import logging
import threading
from typing import Optional

logger = logging.getLogger(__name__)


class ProxyChainServer:
    """A simple HTTP CONNECT proxy that forwards to an upstream proxy."""

    def __init__(self, config: dict):
        self.config = config
        self.local_port = config.get("chain_local_port", 18080)
        self.upstream_host = config.get("proxy_host", "127.0.0.1")
        self.upstream_port = config.get("proxy_port", 7897)
        self.second_hop = config.get("chain_upstream_proxy")  # optional
        self._server: Optional[asyncio.AbstractServer] = None
        self._running = False
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def local_address(self) -> str:
        return f"127.0.0.1:{self.local_port}"

    def start(self) -> None:
        """Start the proxy chain server in a dedicated thread."""
        with self._lock:
            if self._running:
                logger.warning("Proxy chain server already running")
                return

            def _run_loop():
                self._loop = asyncio.new_event_loop()
                asyncio.set_event_loop(self._loop)
                try:
                    self._loop.run_until_complete(self._start_server())
                finally:
                    self._loop.close()
                    self._loop = None

            self._thread = threading.Thread(target=_run_loop, daemon=True)
            self._thread.start()

    async def _start_server(self) -> None:
        """Start the async server."""
        self._server = await asyncio.start_server(
            self._handle_client,
            "127.0.0.1",
            self.local_port,
        )
        self._running = True
        logger.info(f"Proxy chain started on {self.local_address}")
        # Keep the loop running until stop is called
        try:
            await self._server.serve_forever()
        except asyncio.CancelledError:
            pass

    def stop(self) -> None:
        """Stop the proxy chain server."""
        with self._lock:
            if not self._running or not self._loop:
                logger.warning("Proxy chain server not running")
                return

            async def _stop():
                if self._server:
                    self._server.close()
                    await self._server.wait_closed()
                self._running = False
                self._server = None

            # Schedule stop in the server's event loop
            try:
                future = asyncio.run_coroutine_threadsafe(_stop(), self._loop)
                future.result(timeout=5)
                logger.info("Proxy chain stopped")
            except Exception as e:
                logger.error(f"Failed to stop proxy chain: {e}")
                self._running = False
            finally:
                # Stop the loop so the thread's run_until_complete returns
                if self._loop and self._loop.is_running():
                    self._loop.call_soon_threadsafe(self._loop.stop)

    async def _handle_client(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter,
    ) -> None:
        """Handle an incoming client connection."""
        try:
            request_line = await asyncio.wait_for(reader.readline(), timeout=30)
            if not request_line:
                writer.close()
                return

            line = request_line.decode("utf-8", errors="replace").strip()
            method, target, _ = line.split(" ", 2)

            if method.upper() == "CONNECT":
                await self._handle_connect(reader, writer, target)
            else:
                await self._handle_http(reader, writer, line, request_line)
        except ValueError as e:
            logger.warning(f"Malformed request: {e}")
        except Exception as e:
            logger.debug(f"Client handler error: {e}")
        finally:
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass

    async def _handle_connect(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        target: str,
    ) -> None:
        """Handle CONNECT method (HTTPS tunneling)."""
        try:
            upstream_reader, upstream_writer = await asyncio.wait_for(
                asyncio.open_connection(self.upstream_host, self.upstream_port),
                timeout=10,
            )
        except Exception as e:
            logger.error(f"Failed to connect to upstream proxy: {e}")
            writer.write(b"HTTP/1.1 502 Bad Gateway\r\n\r\n")
            await writer.drain()
            return

        upstream_writer.write(f"CONNECT {target} HTTP/1.1\r\nHost: {target}\r\n\r\n".encode())
        await upstream_writer.drain()

        response_line = await asyncio.wait_for(upstream_reader.readline(), timeout=10)
        if b"200" in response_line:
            while True:
                header = await upstream_reader.readline()
                if header == b"\r\n" or header == b"\n" or not header:
                    break

            writer.write(b"HTTP/1.1 200 Connection Established\r\n\r\n")
            await writer.drain()

            await self._pipe(reader, writer, upstream_reader, upstream_writer)
        else:
            writer.write(response_line)
            await writer.drain()
            upstream_writer.close()
            await upstream_writer.wait_closed()

    async def _handle_http(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        request_line_str: str,
        request_line_bytes: bytes,
    ) -> None:
        """Handle plain HTTP requests."""
        upstream_writer = None
        try:
            upstream_reader, upstream_writer = await asyncio.wait_for(
                asyncio.open_connection(self.upstream_host, self.upstream_port),
                timeout=10,
            )
        except Exception as e:
            logger.error(f"Failed to connect to upstream: {e}")
            writer.write(b"HTTP/1.1 502 Bad Gateway\r\n\r\n")
            await writer.drain()
            return

        try:
            upstream_writer.write(request_line_bytes)

            while True:
                header = await asyncio.wait_for(reader.readline(), timeout=30)
                upstream_writer.write(header)
                if header == b"\r\n" or header == b"\n" or not header:
                    break
            await upstream_writer.drain()

            await self._pipe(reader, writer, upstream_reader, upstream_writer)
        except Exception as e:
            logger.debug(f"HTTP handler error: {e}")
            if upstream_writer:
                try:
                    upstream_writer.close()
                    await upstream_writer.wait_closed()
                except Exception:
                    pass

    async def _pipe(
        self,
        client_reader: asyncio.StreamReader,
        client_writer: asyncio.StreamWriter,
        remote_reader: asyncio.StreamReader,
        remote_writer: asyncio.StreamWriter,
    ) -> None:
        """Bidirectional data pipe between client and remote."""
        async def forward(r: asyncio.StreamReader, w: asyncio.StreamWriter):
            try:
                while True:
                    data = await r.read(8192)
                    if not data:
                        break
                    w.write(data)
                    await w.drain()
            except (ConnectionError, asyncio.CancelledError):
                pass
            finally:
                try:
                    w.close()
                except Exception:
                    pass

        try:
            await asyncio.gather(
                forward(client_reader, remote_writer),
                forward(remote_reader, client_writer),
            )
        except Exception:
            pass
