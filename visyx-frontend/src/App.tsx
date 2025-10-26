import { useState, useEffect } from "react";
import {
  RoomContext,
  useTracks,
  VideoTrack,
  ControlBar,
  RoomAudioRenderer,
  GridLayout,
  ParticipantTile
 } from "@livekit/components-react";
import { Room, Track, createLocalVideoTrack } from "livekit-client";
import { useQueryClient, useQuery } from "@tanstack/react-query";
import '@livekit/components-styles';

const BASE_URL = "http://localhost:8080"

const useGetServerConnectionDetails = () => {
  const queryClient = useQueryClient()
  const query = useQuery({ queryKey: ['livekit-token'], queryFn: async () => {
    const response = await fetch(`${BASE_URL}/livekit/commands/connect`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        "participant_identity": "user-1-asdkfjal",
        "participant_name": "User1"
      })
    })
    return await response.json()
  }})
  return query
}

const AnalysisVideoTrack = () => {
  const trackRefs = useTracks([Track.Source.Camera]);
  const analysisTrackRef = trackRefs.find((trackRef) => trackRef.publication.trackName === "analysis_stream")
  return <>
    {analysisTrackRef ? 
      <VideoTrack trackRef={analysisTrackRef} manageSubscription={true}/> :
      <div>Analysis Camera Source is Offline</div>
    }
  </>
}

function MyVideoConference() {
  const tracks = useTracks(
    [
      { source: Track.Source.Camera, withPlaceholder: false },
    ]
  );
  return (
    <GridLayout tracks={tracks} style={{ height: 'calc(90vh - var(--lk-control-bar-height))' }}>
      <ParticipantTile />
    </GridLayout>
  );
}

export function App() {
  const [room] = useState(() => new Room({}));
  const query = useGetServerConnectionDetails()
  
  
  useEffect(() => {
    if (!query.data) {
      return;
    }
    room.connect(query.data?.server_url, query.data?.token, {
      autoSubscribe: true
    }).then(async () => {
      const videoTrack = await createLocalVideoTrack();
      await room.localParticipant.publishTrack(videoTrack);
    });
    return () => {
      room.disconnect();
    };
  }, [room, query.data]);
  return (
    <div className="app">
      <RoomContext.Provider value={room}>
        <div data-lk-theme="default" style={{ height: '100vh' }}>
          <MyVideoConference />
          <RoomAudioRenderer />
          <ControlBar />
        </div>
      </RoomContext.Provider>
      <div>
      </div>
    </div>
  );
}

export default App;
