import React, { useMemo } from "react";
import { Audio, Sequence, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { BRollInsert, WordItem } from "../types";

interface AudioMixerProps {
  audioSrc?: string;
  bgMusicSrc?: string;
  whooshSfxSrc?: string;
  popSfxSrc?: string;
  bgMusicVolume?: number;
  brollInserts: BRollInsert[];
  captions: WordItem[];
}

export const AudioMixer: React.FC<AudioMixerProps> = ({
  audioSrc,
  bgMusicSrc = "assets/bg_music.mp3",
  whooshSfxSrc = "assets/whoosh.mp3",
  popSfxSrc = "assets/pop.mp3",
  bgMusicVolume = 0.08,
  brollInserts,
  captions,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const currentTimeSec = frame / fps;

  // Automated sidechain ducking:
  // Check if a spoken word is active right now
  const isSpeechActive = useMemo(() => {
    for (const w of captions) {
      if (currentTimeSec >= w.start - 0.1 && currentTimeSec <= w.end + 0.15) {
        return true;
      }
    }
    return false;
  }, [captions, currentTimeSec]);

  // Duck background music under speaker voice: never overlay background music over speech
  const dynamicBgVolume = isSpeechActive ? 0.0 : bgMusicVolume * 1.25;

  return (
    <>
      {/* 1. Optional standalone high-fidelity master voice track */}
      {audioSrc && (
        <Audio
          src={audioSrc.startsWith("http") ? audioSrc : staticFile(audioSrc)}
          volume={1.0}
        />
      )}

      {/* 2. Sidechained Background Music Loop */}
      <Audio
        src={staticFile(bgMusicSrc)}
        volume={dynamicBgVolume}
        loop
      />

      {/* 3. Opening Hook Pop SFX */}
      <Sequence from={0} durationInFrames={Math.round(fps * 0.6)}>
        <Audio src={staticFile(popSfxSrc)} volume={0.12} />
      </Sequence>

      {/* 4. Pattern Interrupt Transition Sound Effects for B-Roll */}
      {brollInserts.map((broll, index) => {
        const startFrame = Math.round(broll.start_sec * fps);
        const sfxFile = broll.transition_sfx === "pop" ? popSfxSrc : whooshSfxSrc;

        return (
          <Sequence
            key={`sfx-${index}`}
            from={startFrame}
            durationInFrames={Math.round(fps * 0.8)}
          >
            <Audio src={staticFile(sfxFile)} volume={0.12} />
          </Sequence>
        );
      })}
    </>
  );
};
