import { useEffect, useState } from "react";
import type { Me, SchoolApi } from "./api";

/** My school: undefined while loading, null when I am not in one. */
export function useMySchool(api: SchoolApi, again = 0): Me | null | undefined {
  const [me, setMe] = useState<Me | null | undefined>(undefined);
  useEffect(() => {
    let on = true;
    api.me().then((m) => on && setMe(m), () => on && setMe(null));
    return () => { on = false; };
  }, [api, again]);
  return me;
}
