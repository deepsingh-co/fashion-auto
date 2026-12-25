// R36 · compositions: the film (85 s, with his voice) and the storyboard (one frame per production-sheet row).
import React from "react";
import { Composition } from "remotion";
import { R36 } from "./R36";
import { FRAMES, FPS, WIDTH, HEIGHT, BOARD } from "./layout";

export const Root: React.FC = () => (
  <>
    <Composition id="R36" component={R36} durationInFrames={FRAMES} fps={FPS} width={WIDTH} height={HEIGHT} defaultProps={{}} />
    {/* the finished film in one render: picture + the final sound mix (voice, SFX, music) — what the Gemini package renders */}
    <Composition id="R36Final" component={R36} durationInFrames={FRAMES} fps={FPS} width={WIDTH} height={HEIGHT} defaultProps={{ audioFile: "r36/mix.m4a" }} />
    <Composition id="R36NoCaptions" component={R36} durationInFrames={FRAMES} fps={FPS} width={WIDTH} height={HEIGHT} defaultProps={{ captions: false }} />
    <Composition id="R36Storyboard" component={R36} durationInFrames={BOARD.length} fps={FPS} width={WIDTH} height={HEIGHT} defaultProps={{ frames: BOARD.map((b) => b.f) }} />
  </>
);
