import { useCallback, useEffect, useState } from "react";
import { apiRequest } from "../api/client";

export interface TargetSummary {
  alias: string;
  scope: string;
  paths?: string[];
}

export function useDeployTargets() {
  const [targets, setTargets] = useState<TargetSummary[]>([]);
  const [selectedTarget, setSelectedTarget] = useState("");

  const reload = useCallback(async () => {
    const tg = await apiRequest<{ targets: TargetSummary[] }>("/api/v1/targets");
    const list = tg.targets || [];
    setTargets(list);
    setSelectedTarget((cur) => (cur && list.some((t) => t.alias === cur) ? cur : list[0]?.alias || ""));
  }, []);

  useEffect(() => {
    reload().catch(() => {});
  }, [reload]);

  return { targets, selectedTarget, setSelectedTarget, reload };
}
