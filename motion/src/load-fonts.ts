import { loadFont } from "@remotion/fonts";
import { staticFile, useDelayRender } from "remotion";
import { useEffect, useState } from "react";

const load = () =>
  Promise.all([
    loadFont({ family: "Space Grotesk", url: staticFile("fonts/SpaceGrotesk-Bold.ttf"), weight: "700" }),
    loadFont({ family: "Space Grotesk", url: staticFile("fonts/SpaceGrotesk-Medium.ttf"), weight: "500" }),
    loadFont({ family: "Space Grotesk", url: staticFile("fonts/SpaceGrotesk-Regular.ttf"), weight: "400" }),
    loadFont({ family: "JetBrains Mono", url: staticFile("fonts/JetBrainsMono-Medium.ttf"), weight: "500" }),
    loadFont({ family: "JetBrains Mono", url: staticFile("fonts/JetBrainsMono-Bold.ttf"), weight: "700" }),
  ]);

export const useBrandFonts = () => {
  const { delayRender, continueRender, cancelRender } = useDelayRender();
  const [handle] = useState(() => delayRender("Loading brand fonts"));
  useEffect(() => {
    load()
      .then(() => continueRender(handle))
      .catch((err) => cancelRender(err));
  }, [handle, continueRender, cancelRender]);
};
