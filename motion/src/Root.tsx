import { CalculateMetadataFunction, Composition } from "remotion";
import styleJson from "../../style.json";
import { Reel } from "./Reel";
import type { ReelProps, StyleConfig } from "./types";

const calculateMetadata: CalculateMetadataFunction<ReelProps> = ({ props }) => {
  const { fps, width, height } = props.style.output;
  return {
    fps,
    width,
    height,
    durationInFrames: Math.max(
      1,
      Math.ceil((props.videoDurationSec + props.style.endCard.durationSec) * fps),
    ),
  };
};

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="Reel"
      component={Reel}
      durationInFrames={300}
      fps={30}
      width={1080}
      height={1920}
      calculateMetadata={calculateMetadata}
      defaultProps={{
        videoFile: "",
        videoDurationSec: 6,
        faceFrac: [0.5, 0.4],
        style: styleJson as unknown as StyleConfig,
        pages: [
          {
            startMs: 500,
            endMs: 2500,
            tokens: [
              { text: "style", fromMs: 500, toMs: 900, keyword: false },
              { text: " preview", fromMs: 900, toMs: 1500, keyword: true },
              { text: " captions", fromMs: 1500, toMs: 2100, keyword: false },
            ],
          },
        ],
        zooms: [],
        callouts: [{ atSec: 3.2, durationSec: 2.2, text: "40%" }],
        hook: { text: "Your dashboard is lying to you", accentWord: "lying" },
      }}
    />
  );
};
