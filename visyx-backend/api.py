from fastapi import FastAPI
import os
from livekit import api
from pydantic import BaseModel
from dotenv import load_dotenv
import uvicorn
from fastapi.middleware.cors import CORSMiddleware
from uuid import uuid4


load_dotenv()

class RoomConnectionRequest(BaseModel):
    participant_identity: str
    participant_name: str

class RoomConnectionResponse(BaseModel):
    server_url: str
    token: str

def generate_room_name() -> str:
    return "test-" + str(uuid4())

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.post("/livekit/commands/connect")
async def connect(request: RoomConnectionRequest) -> RoomConnectionResponse:
    lkapi = api.LiveKitAPI()
    room_name = generate_room_name()
    await lkapi.agent_dispatch.create_dispatch(
        api.CreateAgentDispatchRequest(room=room_name, agent_name="visyx-agent")
    )
    
    token = api.AccessToken().with_identity(
            request.participant_identity
        ).with_name(
            request.participant_name
        ).with_grants(
            api.VideoGrants(
                room_join=True,
                room=room_name,
                # allow publishing/subscribing so the participant can see and send tracks
                can_publish=True,
                can_publish_data=True,
                can_subscribe=True
            )
        ).to_jwt()
    return RoomConnectionResponse(
        server_url=os.getenv("LIVEKIT_URL"),
        token=token
    )

def main():
    uvicorn.run(app, host="0.0.0.0", port=8080)


if __name__ == "__main__":
    main()
