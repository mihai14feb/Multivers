import { Config } from '@remotion/cli/config';

// 1080 × 1920, H.264 + AAC, compatibil cu TikTok, Reels și Shorts.
Config.setVideoImageFormat('jpeg');
Config.setCodec('h264');
Config.setPixelFormat('yuv420p');
Config.setCrf(20);
Config.setOverwriteOutput(true);
