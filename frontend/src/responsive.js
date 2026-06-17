import { useMediaQuery } from "react-responsive";

// Desktop = viewport at least 900px wide. Anything narrower is treated as
// mobile/tablet and gets the compact (hamburger) navigation.
export const DESKTOP_MIN_WIDTH = 900;

export function useIsDesktop() {
  return useMediaQuery({ minWidth: DESKTOP_MIN_WIDTH });
}

export function useIsMobile() {
  return useMediaQuery({ maxWidth: DESKTOP_MIN_WIDTH - 1 });
}
