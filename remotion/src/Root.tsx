import { Composition } from "remotion";
import { HelloShort } from "./compositions/HelloShort";
import { Short } from "./compositions/Short";
import type { TimelineProps } from "./types";

const emptyTimeline: TimelineProps = {
  project: "empty",
  style: "tamil-tech-mix",
  canvas: { width: 1080, height: 1920, fps: 30 },
  source: { width: 1080, height: 1920 },
  duration: 1,
  video: "work/cut.mp4",
  captions: [],
  layouts: [],
  zooms: [],
  titles: [],
};

export const RemotionRoot: React.FC = () => {
  return (
    <>
      {/* Driven entirely by timeline.json passed as --props (see editor/render.py). */}
      <Composition
        id="Short"
        component={Short}
        defaultProps={emptyTimeline}
        width={1080}
        height={1920}
        fps={30}
        durationInFrames={30}
        calculateMetadata={({ props }: { props: TimelineProps }) => ({
          width: props.canvas.width,
          height: props.canvas.height,
          fps: props.canvas.fps,
          durationInFrames: Math.max(1, Math.round(props.duration * props.canvas.fps)),
        })}
      />
      <Composition
        id="HelloShort"
        component={HelloShort}
        durationInFrames={60}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={{ title: "வணக்கம்! yte ready" }}
      />
    </>
  );
};
