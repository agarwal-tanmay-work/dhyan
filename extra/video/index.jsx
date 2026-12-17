import { registerRoot, Composition } from "remotion";
import { Dhyan, FRAMES } from "./Dhyan";
const Root = () => <Composition id="Dhyan" component={Dhyan} durationInFrames={FRAMES} fps={30} width={1920} height={1080} />;
registerRoot(Root);
