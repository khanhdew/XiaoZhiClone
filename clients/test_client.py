"""Test client for XiaoZhi Voice Assistant."""

import argparse
import asyncio
import base64
import json
import sys
import wave
from pathlib import Path

import numpy as np

try:
    import websockets
except ImportError:
    print("Please install websockets: pip install websockets")
    sys.exit(1)


async def send_audio_file(ws, audio_path: str):
    """Send an audio file to the server."""
    print(f"Sending audio file: {audio_path}")

    # Read audio file
    with wave.open(audio_path, "rb") as wf:
        sample_rate = wf.getframerate()
        audio_data = wf.readframes(wf.getnframes())

    # Start listening
    await ws.send(json.dumps({"type": "start_listening"}))
    print("Started listening...")

    # Send audio in chunks
    chunk_size = 16000 * 2  # 1 second of 16-bit audio
    for i in range(0, len(audio_data), chunk_size):
        chunk = audio_data[i : i + chunk_size]
        msg = {
            "type": "audio",
            "data": base64.b64encode(chunk).decode("utf-8"),
            "format": "pcm",
            "sample_rate": sample_rate,
        }
        await ws.send(json.dumps(msg))
        await asyncio.sleep(0.1)  # Simulate real-time

    # Stop listening
    await ws.send(json.dumps({"type": "stop_listening"}))
    print("Stopped listening, waiting for response...")


async def send_text(ws, text: str):
    """Send text directly to the server."""
    print(f"Sending text: {text}")
    msg = {
        "type": "text",
        "content": text,
    }
    await ws.send(json.dumps(msg))


async def receive_responses(ws, output_dir: Path):
    """Receive and process responses from the server."""
    audio_chunks = []
    full_response = ""

    try:
        while True:
            message = await asyncio.wait_for(ws.recv(), timeout=60.0)
            data = json.loads(message)

            msg_type = data.get("type")

            if msg_type == "status":
                print(f"Status: {data['status']}")

            elif msg_type == "transcription":
                print(f"Transcription: {data['text']}")

            elif msg_type == "llm_chunk":
                text = data.get("text", "")
                if text:
                    print(text, end="", flush=True)
                    full_response += text
                if data.get("is_final"):
                    print()  # New line after complete response

            elif msg_type == "audio_response":
                audio_data = base64.b64decode(data["data"])
                audio_chunks.append(audio_data)
                if data.get("is_final"):
                    print("Received complete audio response")
                    # Save audio to file
                    if audio_chunks:
                        output_path = output_dir / "response.wav"
                        save_audio(audio_chunks, output_path, data.get("sample_rate", 24000))
                        print(f"Audio saved to: {output_path}")
                    return

            elif msg_type == "error":
                print(f"Error: {data['message']}")
                return

    except asyncio.TimeoutError:
        print("Timeout waiting for response")
    except Exception as e:
        print(f"Error: {e}")


def save_audio(chunks: list[bytes], path: Path, sample_rate: int):
    """Save audio chunks to WAV file."""
    audio_data = b"".join(chunks)

    # Convert PCM to numpy array
    audio_array = np.frombuffer(audio_data, dtype=np.int16)

    # Write to WAV file
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)  # 16-bit
        wf.setframerate(sample_rate)
        wf.writeframes(audio_array.tobytes())


async def interactive_mode(ws, output_dir: Path):
    """Interactive text mode."""
    print("\nInteractive mode. Type your message or 'quit' to exit.")
    print("-" * 50)

    while True:
        try:
            user_input = input("\nYou: ").strip()
            if not user_input:
                continue
            if user_input.lower() in ["quit", "exit", "q"]:
                break

            await send_text(ws, user_input)
            await receive_responses(ws, output_dir)

        except KeyboardInterrupt:
            break

    print("\nGoodbye!")


async def main():
    parser = argparse.ArgumentParser(description="XiaoZhi Voice Assistant Test Client")
    parser.add_argument(
        "--server",
        default="ws://localhost:8000/ws",
        help="WebSocket server URL",
    )
    parser.add_argument(
        "--audio",
        help="Path to audio file to send",
    )
    parser.add_argument(
        "--text",
        help="Text message to send",
    )
    parser.add_argument(
        "--interactive",
        "-i",
        action="store_true",
        help="Interactive text mode",
    )
    parser.add_argument(
        "--output",
        "-o",
        default="./output",
        help="Output directory for audio responses",
    )

    args = parser.parse_args()

    # Create output directory
    output_dir = Path(args.output)
    output_dir.mkdir(exist_ok=True)

    print(f"Connecting to {args.server}...")

    try:
        async with websockets.connect(args.server) as ws:
            print("Connected!")

            if args.audio:
                await send_audio_file(ws, args.audio)
                await receive_responses(ws, output_dir)

            elif args.text:
                await send_text(ws, args.text)
                await receive_responses(ws, output_dir)

            elif args.interactive:
                await interactive_mode(ws, output_dir)

            else:
                # Default: interactive mode
                await interactive_mode(ws, output_dir)

    except ConnectionRefusedError:
        print("Error: Could not connect to server. Is it running?")
    except Exception as e:
        print(f"Error: {e}")


if __name__ == "__main__":
    asyncio.run(main())
