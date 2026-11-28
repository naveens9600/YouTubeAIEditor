import { Config } from "@remotion/cli/config";

Config.setVideoImageFormat("jpeg");
Config.setJpegQuality(95);
Config.setCodec("h264");
Config.setCrf(17);
Config.setPixelFormat("yuv420p");
// 2-core laptop: keep concurrency modest to avoid thrashing.
Config.setConcurrency(2);
Config.setOverwriteOutput(true);
