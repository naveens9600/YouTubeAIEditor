import { Composition } from "remotion";
import { HelloShort } from "./compositions/HelloShort";
import { Short } from "./compositions/Short";
import { Thumbnail, type ThumbProps } from "./compositions/Thumbnail";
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
        id="Thumbnail"
        component={Thumbnail}
        width={1080}
        height={1920}
        fps={30}
        durationInFrames={1}
        calculateMetadata={({ props }: { props: ThumbProps }) => ({ width: props.W ?? 1080, height: props.H ?? 1920 })}
        defaultProps={{
          variant: "face", face: "work/thumb/face.png", srcW: 1080, srcH: 1920,
          faceBox: { cx: 0.5, cy: 0.2, h: 0.18 }, kicker: "Title", line1: "BIG", line2: "TEXT",
          badge: null, accent: "#22C55E", proof: null, proofSize: null, blur: [],
        } as ThumbProps}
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
