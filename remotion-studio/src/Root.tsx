import React from "react";
import { Composition } from "remotion";
import { ViceClipMasterReel } from "./ViceClipMasterReel";
import { RemotionInputProps } from "./types";

const sampleDefaultProps: RemotionInputProps = {
  clip_id: "clip_sample",
  video_src: "speaker_clip_1.mp4",
  audio_src: undefined,
  fps: 30,
  duration_in_frames: 450, // 15 seconds default
  hook_banner: "YEH SECRET DEKHO!",
  captions: [
    { word: "YAAR", start: 0.2, end: 0.6, is_emphasis: true },
    { word: "AAJ", start: 0.65, end: 0.95 },
    { word: "HUM", start: 1.0, end: 1.25 },
    { word: "BAAT", start: 1.3, end: 1.6 },
    { word: "KARENGE", start: 1.65, end: 2.1, is_emphasis: true },
    { word: "AI", start: 2.2, end: 2.6, is_emphasis: true },
    { word: "KE", start: 2.65, end: 2.85 },
    { word: "FUTURE", start: 2.9, end: 3.3, is_emphasis: true },
    { word: "KE", start: 3.35, end: 3.55 },
    { word: "BAARE", start: 3.6, end: 3.9 },
    { word: "MEIN", start: 3.95, end: 4.2 },
  ],
  zoom_keyframes: [1.5, 4.0, 7.5],
  broll_inserts: [],
  face_track: [
    { frame: 0, time_sec: 0.0, x: 0.5 },
    { frame: 150, time_sec: 5.0, x: 0.52 },
    { frame: 300, time_sec: 10.0, x: 0.48 },
  ],
  bg_music_src: "assets/bg_music.mp3",
  whoosh_sfx_src: "assets/whoosh.wav",
  pop_sfx_src: "assets/pop.wav",
  bg_music_volume: 0.08,
};

export const Root: React.FC = () => {
  return (
    <>
      <Composition<any, RemotionInputProps>
        id="ViceClipMasterReel"
        component={ViceClipMasterReel}
        durationInFrames={sampleDefaultProps.duration_in_frames}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={sampleDefaultProps}
        calculateMetadata={async ({ props }) => {
          return {
            durationInFrames: Number(props.duration_in_frames) || 900,
            fps: Number(props.fps) || 30,
            width: 1080,
            height: 1920,
          };
        }}
      />
    </>
  );
};
