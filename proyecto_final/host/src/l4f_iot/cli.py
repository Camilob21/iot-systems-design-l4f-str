"""Command-line entry points for the natively hosted services."""

import argparse
import asyncio
import json
import logging
import signal
from pathlib import Path
from statistics import median

import aiocoap
from dotenv import load_dotenv

from .bridge import run_bridge
from .coap_client import CoapClient, CoapFailure
from .config import load_nodes, load_settings
from .simulator import SCENARIOS, simulate

LOG = logging.getLogger(__name__)


def positive_int(text):
    number = int(text)
    if number <= 0:
        raise argparse.ArgumentTypeError("Se requiere un entero positivo")
    return number


def parser():
    cli = argparse.ArgumentParser(prog="l4f-iot")
    commands = cli.add_subparsers(dest="action", required=True)
    for action in ("bridge", "coap", "bot"):
        command = commands.add_parser(action)
        if action != "bot":
            command.add_argument("--nodes", type=Path, default=Path("config/nodes.local.yaml"))
        if action != "coap":
            command.add_argument("--thresholds", type=Path, default=Path("config/thresholds.example.yaml"))
        else:
            command.add_argument("method", choices=("get",))
            command.add_argument("--node", choices=("s", "c"), required=True)
            command.add_argument("--path", choices=("/env/temp", "/sys/health", "/act/valve"), required=True)
            command.add_argument("--count", default=1, type=positive_int)
    simulator = commands.add_parser("simulate")
    simulator.add_argument("--scenario", choices=SCENARIOS, default="normal")
    simulator.add_argument("--interval", default=5, type=positive_int)
    return cli


async def diagnose(args, nodes):
    node = nodes[args.node]
    resource = args.path.lstrip("/")
    if resource not in node["resources"]:
        raise ValueError("El nodo no ofrece ese recurso")
    context = await aiocoap.Context.create_client_context()
    rtts = []
    try:
        client = CoapClient(context)
        for _ in range(args.count):
            try:
                result = await client.get(node, resource)
            except CoapFailure as exc:
                print(f"Error: {exc}")
                continue
            rtts.append(result.rtt_ms)
            print(json.dumps({
                "code": "2.05", "cbor": result.fields, "max_age_s": result.max_age,
                "rtt_ms": round(result.rtt_ms, 3),
            }, allow_nan=False))
    finally:
        await context.shutdown()
    print(f"{len(rtts)}/{args.count} respuestas válidas")
    if rtts:
        print(f"RTT mín/mediana/máx: {min(rtts):.2f}/{median(rtts):.2f}/{max(rtts):.2f} ms")
    return int(len(rtts) != args.count)


async def serve(args):
    if args.action == "coap":
        return await diagnose(args, load_nodes(args.nodes))
    load_dotenv(dotenv_path=Path(".env"), override=False)
    loop = asyncio.get_running_loop()
    task = asyncio.current_task()
    loop.add_signal_handler(signal.SIGTERM, task.cancel)
    try:
        if args.action == "bot":
            from .telegram_bot import run_bot

            return await run_bot(load_settings(args.thresholds))
        if args.action == "bridge":
            await run_bridge(load_nodes(args.nodes), load_settings(args.thresholds))
        else:
            await simulate(args.scenario, args.interval)
    except asyncio.CancelledError:
        return 130
    finally:
        loop.remove_signal_handler(signal.SIGTERM)
    return 0


def main(argv=None):
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parser().parse_args(argv)
    try:
        return asyncio.run(serve(args))
    except KeyboardInterrupt:
        return 130
    except (ValueError, OSError, ImportError) as exc:
        LOG.error("%s", exc)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
