import React, { useEffect, useState } from "react";
import { AlertTriangle, X } from "lucide-react";

interface Props {
  open: boolean;
  title: string;
  targetName: string;
  preview: any;
  loading?: boolean;
  onConfirm: (exactName: string, forceUnlock: boolean) => Promise<void>;
  onClose: () => void;
}

export const ConfirmDeleteModal: React.FC<Props> = ({
  open,
  title,
  targetName,
  preview,
  loading,
  onConfirm,
  onClose,
}) => {
  const [typed, setTyped] = useState("");
  const [forceUnlock, setForceUnlock] = useState(false);

  useEffect(() => {
    if (open) {
      setTyped("");
      setForceUnlock(false);
      const onKey = (e: KeyboardEvent) => {
        if (e.key === "Escape") onClose();
      };
      window.addEventListener("keydown", onKey);
      return () => window.removeEventListener("keydown", onKey);
    }
  }, [open, onClose]);

  if (!open) return null;
  const blockers: string[] = preview?.blockers || [];
  const canConfirm = typed.trim() === targetName && (blockers.length === 0 || forceUnlock);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/45 p-4 backdrop-blur-[2px]"
      onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}
    >
      <div className="panel w-full max-w-lg p-5 shadow-xl" role="dialog" aria-modal="true">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2 font-semibold" style={{ color: "var(--danger)" }}>
            <AlertTriangle className="h-5 w-5" />
            <span>{title}</span>
          </div>
          <button onClick={onClose} className="rounded p-1 hover:bg-slate-100 dark:hover:bg-slate-800" aria-label="关闭">
            <X className="h-4 w-4" />
          </button>
        </div>

        <p className="mb-3 text-sm" style={{ color: "var(--ink-secondary)" }}>
          默认采用保守软删除，将移入 <code className="font-mono">vault/.trash/</code>，随时可在回收站一键恢复。
        </p>

        {preview?.impact && (
          <div className="panel-muted mb-3 space-y-1 p-3 text-xs" style={{ color: "var(--ink-secondary)" }}>
            <div>包含自定义副本：{preview.impact.has_custom ? "是" : "否"}</div>
            <div>当前试用挂载：{preview.impact.is_active ? "是" : "否"}</div>
            <div>引用它的 Profile：{(preview.impact.referenced_by_profiles || []).join(", ") || "无"}</div>
            <div>外部部署目标：{(preview.impact.deployed_targets || []).join(", ") || "无"}</div>
          </div>
        )}

        {blockers.length > 0 && (
          <div
            className="mb-3 rounded-lg border p-3 text-xs"
            style={{ background: "var(--warn-soft)", borderColor: "var(--warn-border)", color: "var(--warn)" }}
          >
            <div className="mb-1 font-semibold">触发高价值资产防误删硬锁：</div>
            <ul className="list-disc space-y-0.5 pl-4">
              {blockers.map((b, idx) => (
                <li key={idx}>{b}</li>
              ))}
            </ul>
            <label className="mt-2 flex items-center gap-2 font-medium">
              <input
                type="checkbox"
                checked={forceUnlock}
                onChange={(e) => setForceUnlock(e.target.checked)}
              />
              我已确认影响范围，强制解锁并移入回收站
            </label>
          </div>
        )}

        <label className="mb-1 block text-xs font-medium" style={{ color: "var(--ink-secondary)" }}>
          请输入精确名称 <code className="font-mono font-semibold">{targetName}</code> 以确认：
        </label>
        <input
          value={typed}
          onChange={(e) => setTyped(e.target.value)}
          placeholder={targetName}
          className="field mb-4 w-full px-3 py-2 font-mono"
        />

        <div className="flex justify-end gap-2">
          <button className="btn-ghost px-3 py-1.5 text-sm" onClick={onClose}>
            取消
          </button>
          <button
            className="btn-danger px-3 py-1.5 text-sm"
            disabled={!canConfirm || loading}
            onClick={() => onConfirm(typed.trim(), forceUnlock)}
          >
            {loading ? "处理中..." : "移入回收站"}
          </button>
        </div>
      </div>
    </div>
  );
};
