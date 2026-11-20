import React, { useMemo } from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { loadFont as loadMontserrat } from "@remotion/google-fonts/Montserrat";
import { loadFont as loadInter } from "@remotion/google-fonts/Inter";
import { loadFont as loadPlayfair } from "@remotion/google-fonts/PlayfairDisplay";
import { loadFont as loadCaveat } from "@remotion/google-fonts/Caveat";
import { loadFont as loadPoppins } from "@remotion/google-fonts/Poppins";
import { loadFont as loadCinzel } from "@remotion/google-fonts/Cinzel";

import { RemotionInputProps } from "./types";
import { TrackedSpeakerLayer } from "./components/TrackedSpeakerLayer";
import { BRollOverlayLayer } from "./components/BRollOverlayLayer";
import { HookTitleCard } from "./components/HookTitleCard";
import { ViralHinglishCaptionsLayer } from "./components/ViralHinglishCaptionsLayer";
import { AudioMixer } from "./components/AudioMixer";

// Motion Primitives
import {
  KineticTakeoverCard,
  HeroKeywordSlam,
} from "./primitives/KineticTypographyPrimitives";
import {
  DotMatrixPercentageGrid,
  RollingCounter,
} from "./primitives/DataVizPrimitives";
import {
  ParchmentPaperBackdrop,
  DarkUIDotGrid,
  AuroraMeshGradient,
  AudioSineWaveRibbons,
  FilmGrainOverlay,
} from "./primitives/DynamicBackdropPrimitives";

// Pre-load essential Google Fonts with Latin subset and warning suppression
loadMontserrat("normal", { weights: ["700", "900"], subsets: ["latin"], ignoreTooManyRequestsWarning: true });
loadInter("normal", { weights: ["600", "700", "800"], subsets: ["latin"], ignoreTooManyRequestsWarning: true });
loadPlayfair("normal", { weights: ["700", "900"], subsets: ["latin"], ignoreTooManyRequestsWarning: true });
loadCaveat("normal", { weights: ["700"], subsets: ["latin"], ignoreTooManyRequestsWarning: true });
loadPoppins("normal", { weights: ["700", "800", "900"], subsets: ["latin"], ignoreTooManyRequestsWarning: true });
loadCinzel("normal", { weights: ["700", "900"], subsets: ["latin"], ignoreTooManyRequestsWarning: true });

export const ViralReel: React.FC<RemotionInputProps> = ({
  video_src,
  audio_src,
  hook_banner,
  captions,
  zoom_keyframes,
  broll_inserts,
  face_track,
  bg_music_src = "assets/bg_music.mp3",
  whoosh_sfx_src = "assets/whoosh.mp3",
  pop_sfx_src = "assets/pop.mp3",
  bg_music_volume = 0.08,
  preset,
  scene_beats = [],
}) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const currentTimeSec = frame / fps;

  // Active scene beat based on timestamp
  const currentBeat = useMemo(() => {
    if (!scene_beats || scene_beats.length === 0) return null;
    return scene_beats.find(
      (b) => currentTimeSec >= b.start_sec && currentTimeSec <= b.end_sec
    );
  }, [scene_beats, currentTimeSec]);

  const canvasMode = preset?.canvas_mode || "full_bleed";
  const backgroundColor = preset?.color_palette?.background || "#000000";
  const headlineFont = preset?.font_pairing?.headline_font || "Montserrat";

  return (
    <AbsoluteFill
      style={{
        backgroundColor,
        fontFamily: headlineFont,
        overflow: "hidden",
      }}
    >
      {/* ===================================================================== */}
      {/* Backdrop Layers                                                       */}
      {/* ===================================================================== */}
      {canvasMode === "parchment_paper" && <ParchmentPaperBackdrop />}
      {canvasMode === "grid_dark" && <DarkUIDotGrid />}
      {preset?.overlay_decorations?.aurora && <AuroraMeshGradient />}
      {preset?.overlay_decorations?.audio_wave_ribbons && (
        <AudioSineWaveRibbons
          color={preset.color_palette.primary}
          secondaryColor={preset.color_palette.accent}
        />
      )}

      {/* ===================================================================== */}
      {/* Layer 1: Speaker Video with Framing & Face Tracking                   */}
      {/* ===================================================================== */}
      <TrackedSpeakerLayer
        videoSrc={video_src}
        faceTrack={face_track}
        zoomKeyframes={zoom_keyframes}
        preset={preset}
        layoutModeOverride={currentBeat?.layout_mode}
      />

      {/* ===================================================================== */}
      {/* Layer 2: Pattern Interrupt B-Roll Overlays                            */}
      {/* ===================================================================== */}
      <BRollOverlayLayer brollInserts={broll_inserts} />

      {/* ===================================================================== */}
      {/* Layer 3: Opening Hook Title Card (0.0s - 3.5s)                        */}
      {/* ===================================================================== */}
      <HookTitleCard title={hook_banner} preset={preset} />

      {/* ===================================================================== */}
      {/* Layer 4: Beat-Synced Motion & Data-Viz Primitives                     */}
      {/* ===================================================================== */}
      {currentBeat && (
        <div
          style={{
            position: "absolute",
            top: 0,
            left: 0,
            width,
            height,
            pointerEvents: "none",
            display: "flex",
            justifyContent: "center",
            alignItems: "center",
            zIndex: 45,
          }}
        >
          {/* A. Full-Screen Kinetic Typography Takeover */}
          {currentBeat.layout_mode === "kinetic_text_takeover" && (
            <KineticTakeoverCard
              headlineText={currentBeat.headline_text || hook_banner}
              backgroundColor={canvasMode === "parchment_paper" ? "#F5EFE6" : "#0B0F19"}
              textColor={canvasMode === "parchment_paper" ? "#1F1B16" : "#FFFFFF"}
              highlightColor={preset?.color_palette?.highlight || "#FFE600"}
              fontFamily={headlineFont}
              hasParchmentTexture={canvasMode === "parchment_paper"}
            />
          )}

          {/* B. 10x10 Dot-Matrix Percentage Grid */}
          {currentBeat.primitive_type === "dot_matrix" && (
            <div style={{ position: "absolute", bottom: 480 }}>
              <DotMatrixPercentageGrid
                percentage={currentBeat.stat_value || 5}
                label={currentBeat.stat_label || "RETENTION RATE"}
                primaryColor={preset?.color_palette?.primary || "#00F0FF"}
              />
            </div>
          )}

          {/* C. Rolling Stat Counter */}
          {currentBeat.primitive_type === "rolling_counter" && (
            <div style={{ position: "absolute", bottom: 490 }}>
              <RollingCounter
                targetValue={currentBeat.stat_value || 100}
                label={currentBeat.stat_label || "GROWTH"}
                color={preset?.color_palette?.highlight || "#FFE600"}
              />
            </div>
          )}

          {/* D. Hero Keyword Slam (Suppressed during first 2.5s to prevent duplicate with HookTitleCard) */}
          {currentBeat.primitive_type === "hero_keyword_slam" && currentTimeSec > 2.5 && (
            <div style={{ position: "absolute", top: 380 }}>
              <HeroKeywordSlam
                text={currentBeat.headline_text || "SECRET"}
                primaryColor={preset?.color_palette?.primary || "#FFE600"}
                accentColor={preset?.color_palette?.accent || "#FF0055"}
                fontFamily={headlineFont}
              />
            </div>
          )}
        </div>
      )}

      {/* ===================================================================== */}
      {/* Layer 5: Romanized Hinglish Subtitles Layer                           */}
      {/* ===================================================================== */}
      {/* Hide standard subtitles momentarily if full-screen takeover is active */}
      {currentBeat?.layout_mode !== "kinetic_text_takeover" && (
        <ViralHinglishCaptionsLayer captions={captions} preset={preset} />
      )}

      {/* ===================================================================== */}
      {/* Layer 6: Film Grain / Letterbox Overlays                              */}
      {/* ===================================================================== */}
      {preset?.overlay_decorations?.film_grain && <FilmGrainOverlay />}
      {preset?.overlay_decorations?.letterbox_bars && (
        <>
          <div style={{ position: "absolute", top: 0, left: 0, width, height: 120, backgroundColor: "#000", zIndex: 80 }} />
          <div style={{ position: "absolute", bottom: 0, left: 0, width, height: 120, backgroundColor: "#000", zIndex: 80 }} />
        </>
      )}

      {/* Optional Brand Watermark */}
      {preset?.watermark_text && (
        <div
          style={{
            position: "absolute",
            top: 60,
            left: 60,
            zIndex: 60,
            fontFamily: "Inter",
            fontWeight: 700,
            fontSize: 22,
            color: "rgba(255, 255, 255, 0.4)",
            letterSpacing: "0.08em",
            textTransform: "lowercase",
          }}
        >
          {preset.watermark_text}
        </div>
      )}

      {/* ===================================================================== */}
      {/* Layer 7: Dynamic Audio Master & Sound Effects                         */}
      {/* ===================================================================== */}
      <AudioMixer
        audioSrc={audio_src}
        bgMusicSrc={bg_music_src}
        whooshSfxSrc={whoosh_sfx_src}
        popSfxSrc={pop_sfx_src}
        bgMusicVolume={bg_music_volume}
        brollInserts={broll_inserts}
        captions={captions}
      />
    </AbsoluteFill>
  );
};
