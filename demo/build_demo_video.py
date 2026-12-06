import asyncio
import os
import subprocess
import sys
import time
from pathlib import Path
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
SCREENSHOTS = ROOT / "screenshots"
AUDIO_DIR = ROOT / "demo" / "audio"
FRAMES_DIR = ROOT / "demo" / "frames"
OUTPUT_MP4 = ROOT / "demo" / "qguard8004_demo_1080p.mp4"
PORT = 18830

SEGMENTS = [
    (
        "00_intro",
        "QGuard8004. A Post-Quantum E R C 8004 Agent Registry and t U S D 8 x402 spending-cap escrow engineered for the QDay Aevum Testnet."
    ),
    (
        "01_aevum_chain_registry",
        "Starting on the Aevum Registry tab, QGuard8004 probes QDay Chain ID 44005 and the live t U S D 8 token contract, displaying registered agents, post-quantum key commitments, reputation scores, and daily budget utilization."
    ),
    (
        "02_tusd8_x402_settlement",
        "Next, the x402 Settlement Simulator tests legitimate agent payouts alongside adversarial cap breaches, missing post-quantum keys, and replay nonce attacks, producing deterministic SHA-256 settlement receipts."
    ),
    (
        "03_solidity_calldata_builder",
        "Engineers inspect QGuard8004Vault dot sol directly and generate ready-to-broadcast EVM calldata for registering post-quantum agents on QDay Aevum."
    ),
    (
        "04_architecture_audit_pack",
        "The architecture overview maps the complete HTTP 402 to 200 guardrail flow with deep links to the Aevum block explorer and test commands."
    ),
    (
        "05_closing",
        "Zero external Python dependencies, fourteen passing unit and integration tests, live QDay Aevum RPC verification, and MIT open source. Built for Aevum Builder Challenge 1."
    ),
]


async def render_title_card(page, out_path: Path, kicker: str, headline: str, sub: str):
    html = f"""
    <html><body style="margin:0;width:1920px;height:1080px;background:linear-gradient(135deg,#090714 0%,#171033 55%,#082f49 100%);
      font-family:'Segoe UI',sans-serif;display:flex;align-items:center;justify-content:center;color:#f1f5f9;">
      <div style="width:1360px;background:rgba(16,13,34,0.95);border:1px solid #2d2457;border-radius:26px;padding:74px;box-shadow:0 30px 70px rgba(0,0,0,0.5);">
        <div style="font-size:22px;font-weight:800;color:#c084fc;letter-spacing:2px;text-transform:uppercase;">{kicker}</div>
        <div style="font-size:66px;font-weight:800;letter-spacing:-1.8px;line-height:1.12;margin:20px 0;">{headline}</div>
        <div style="font-size:29px;color:#94a3b8;line-height:1.45;">{sub}</div>
        <div style="margin-top:42px;display:inline-block;background:rgba(168,85,247,0.16);color:#c084fc;border:1px solid rgba(168,85,247,0.45);padding:12px 24px;border-radius:999px;font-size:21px;font-weight:700;">
          Aevum Builder Challenge #1 (QDay) · Post-Quantum EVM Chain ID 44005
        </div>
      </div>
    </body></html>"""
    await page.set_viewport_size({"width": 1920, "height": 1080})
    await page.set_content(html)
    await page.screenshot(path=str(out_path))


async def capture_scenes():
    SCREENSHOTS.mkdir(parents=True, exist_ok=True)
    FRAMES_DIR.mkdir(parents=True, exist_ok=True)
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env["PORT"] = str(PORT)
    server = subprocess.Popen(
        [sys.executable, "-m", "src.server"],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        for _ in range(30):
            try:
                import urllib.request
                opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                with opener.open(f"http://127.0.0.1:{PORT}/api/health", timeout=2) as r:
                    if r.status == 200:
                        break
            except Exception:
                time.sleep(0.3)

        async with async_playwright() as pw:
            browser = await pw.chromium.launch()
            page = await browser.new_page(viewport={"width": 1440, "height": 860})

            await render_title_card(
                page,
                FRAMES_DIR / "00_intro.png",
                "AEVUM BUILDER CHALLENGE #1 · QDAY TESTNET",
                "QGuard8004: Post-Quantum ERC-8004 & tUSD8 x402 Escrow",
                "Live QDay Chain 44005 RPC, ML-DSA commitments, spending caps & replay-proof HTTP 402 settlement.",
            )

            await page.set_viewport_size({"width": 1440, "height": 860})
            await page.goto(f"http://127.0.0.1:{PORT}/", wait_until="networkidle")
            await page.wait_for_function(
                "document.getElementById('rpcText').textContent.indexOf('Probing') === -1",
                timeout=20000,
            )
            await asyncio.sleep(0.9)

            # Shot 1: Chain Telemetry & ERC-8004 Agents
            await page.screenshot(path=str(SCREENSHOTS / "01_aevum_chain_registry.png"))
            await page.screenshot(path=str(FRAMES_DIR / "01_aevum_chain_registry.png"))

            # Shot 2: x402 Settlement Simulator (trigger 1 approved + 1 blocked for rich table)
            await page.click("#btnTabX402")
            await asyncio.sleep(0.5)
            await page.click("#btnSimulatePay")
            await asyncio.sleep(0.5)
            await page.click("#btnSimulateReplay")
            await asyncio.sleep(0.6)
            await page.screenshot(path=str(SCREENSHOTS / "02_tusd8_x402_settlement.png"))
            await page.screenshot(path=str(FRAMES_DIR / "02_tusd8_x402_settlement.png"))

            # Shot 3: Solidity Contract & Calldata Builder
            await page.click("#btnTabSolidity")
            await asyncio.sleep(0.7)
            await page.screenshot(path=str(SCREENSHOTS / "03_solidity_calldata_builder.png"))
            await page.screenshot(path=str(FRAMES_DIR / "03_solidity_calldata_builder.png"))

            # Shot 4: Architecture Diagram & Spec
            await page.click("#btnTabArch")
            await asyncio.sleep(0.6)
            await page.screenshot(path=str(SCREENSHOTS / "04_architecture_audit_pack.png"))
            await page.screenshot(path=str(FRAMES_DIR / "04_architecture_audit_pack.png"))

            await render_title_card(
                page,
                FRAMES_DIR / "05_closing.png",
                "QGUARD8004 · OPEN SOURCE MIT",
                "Post-Quantum Guardrails for Agentic Commerce",
                "github.com/briantrivo/qguard8004-aevum  |  briantrivo.github.io/qguard8004-aevum/",
            )

            await browser.close()
    finally:
        server.terminate()
        server.wait(timeout=5)


def synthesize_audio() -> list[tuple[Path, Path, float]]:
    items: list[tuple[Path, Path, float]] = []
    for name, text in SEGMENTS:
        mp3 = AUDIO_DIR / f"{name}.mp3"
        img = FRAMES_DIR / f"{name}.png"
        subprocess.run(
            [
                sys.executable, "-m", "edge_tts",
                "--voice", "en-US-AndrewNeural",
                "--rate", "+4%",
                "--text", text,
                "--write-media", str(mp3),
            ],
            check=True,
        )
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(mp3)],
            capture_output=True, text=True, check=True,
        )
        dur = max(float(probe.stdout.strip()) + 0.45, 4.0)
        items.append((img, mp3, dur))
    return items


def render_mp4(items: list[tuple[Path, Path, float]]) -> None:
    clips: list[Path] = []
    for idx, (img, mp3, dur) in enumerate(items):
        clip = FRAMES_DIR / f"clip_{idx:02d}.mp4"
        subprocess.run(
            [
                "ffmpeg", "-y", "-loop", "1", "-t", f"{dur:.3f}", "-i", str(img),
                "-i", str(mp3),
                "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=#090714,format=yuv420p",
                "-c:v", "libx264", "-r", "30", "-preset", "veryfast", "-crf", "20",
                "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-shortest",
                str(clip),
            ],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        clips.append(clip)

    concat_txt = FRAMES_DIR / "concat.txt"
    concat_txt.write_text("".join(f"file '{c.as_posix()}'\n" for c in clips), encoding="utf-8")
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(OUTPUT_MP4)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    print(f"VIDEO_RENDERED: {OUTPUT_MP4} ({OUTPUT_MP4.stat().st_size} bytes)")


def main() -> None:
    asyncio.run(capture_scenes())
    items = synthesize_audio()
    render_mp4(items)


if __name__ == "__main__":
    main()
