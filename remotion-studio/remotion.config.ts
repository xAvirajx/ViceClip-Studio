import { Config } from "@remotion/cli/config";

Config.setVideoImageFormat("jpeg");
Config.setOverwriteOutput(true);
Config.setChromiumOpenGlRenderer("swangle");
Config.setConcurrency(2);
Config.setOffthreadVideoCacheSizeInBytes(536870912); // 512MB
Config.setTimeoutInMilliseconds(120000); // 120s
