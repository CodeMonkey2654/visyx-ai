import asyncio
import logging
from dotenv import load_dotenv
from livekit import rtc
from livekit.agents import (
    AutoSubscribe,
    JobContext,
    WorkerOptions,
    cli,
)
from ultralytics import YOLO
import numpy as np
import cv2
import inspect

load_dotenv()
logger = logging.getLogger("analysis-parser")

ANALYSIS_STREAM_NAME = "analysis_stream"
MODEL_PATH = "bestx.pt"

model = YOLO(MODEL_PATH)

async def entrypoint(ctx: JobContext):
    logger.info(f"connecting to room {ctx.room.name}")
    await ctx.connect(auto_subscribe=AutoSubscribe.VIDEO_ONLY)

    # wait for the first participant to connect
    participant: rtc.Participant = await ctx.wait_for_participant()
    stream = rtc.VideoStream.from_participant(
        participant=participant,
        track_source=rtc.TrackSource.SOURCE_CAMERA,
    )
    width = None
    height = None
    async for video_event in stream:
        width = video_event.frame.width
        height = video_event.frame.height
        break
    source = rtc.VideoSource(width=width, height=height)
    track = rtc.LocalVideoTrack.create_video_track(ANALYSIS_STREAM_NAME, source)
    # Publish with an explicit name so the frontend can discover the track by name
    await ctx.room.local_participant.publish_track(
        track,
        rtc.TrackPublishOptions(source=rtc.TrackSource.SOURCE_CAMERA),
    )
    queue = asyncio.Queue(maxsize=1000)

    async def _process_input():
        async for video_event in stream:
            frame = video_event.frame
            brga_frame = frame.convert(type=rtc.VideoBufferType.BGRA)
            arr = np.frombuffer(brga_frame.data, dtype=np.uint8)
            bgra = arr.reshape((frame.height, frame.width, 4))
            bgr = cv2.cvtColor(bgra, cv2.COLOR_BGRA2BGR)
            results = model.predict(bgr)
            rendered = results[0].plot()
            rgba = cv2.cvtColor(rendered, cv2.COLOR_RGB2RGBA)
            rendered_bytes = rgba.tobytes()
            rendered_frame = rtc.VideoFrame(
                height=frame.height, width=frame.width, type=rtc.VideoBufferType.RGBA, data=rendered_bytes
            )
            # Respect queue backpressure instead of using non-blocking puts
            try:
                await queue.put(rendered_frame)
            except asyncio.CancelledError:
                break

    async def _process_video_done_frames():
        # Consumer loop: await on queue.get() so we don't busy-wait
        while True:
            try:
                frame = await queue.get()
            except asyncio.CancelledError:
                break

            try:
                # capture_frame may be synchronous (return None) or async; only await if awaitable
                result = source.capture_frame(frame)
                if inspect.isawaitable(result):
                    await result
            except Exception as e:
                logger.exception("error capturing frame: %s", e)
            finally:
                try:
                    queue.task_done()
                except Exception:
                    pass


    await asyncio.gather(
        asyncio.create_task(_process_input()),
        asyncio.create_task(_process_video_done_frames())
    )


if __name__ == "__main__":
    cli.run_app(
        WorkerOptions(
            entrypoint_fnc=entrypoint,
        ),
    )