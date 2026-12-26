import React from "react";

export const DiffViewer: React.FC<{ diff: string; emptyLabel?: string }> = ({
  diff,
  emptyLabel = "当前无差异内容",
}) => {
  if (!diff || !diff.trim()) {
    return (
      <div className="panel-muted px-4 py-6 text-center text-sm" style={{ color: "var(--ink-muted)" }}>
        {emptyLabel}
      </div>
    );
  }
  const lines = diff.split("\n");
  return (
    <pre
      className="overflow-x-auto rounded-lg border p-3 text-xs leading-5 font-mono"
      style={{ borderColor: "var(--border)", background: "var(--surface-muted)" }}
    >
      {lines.map((line, i) => {
        let cls = "";
        if (line.startsWith("@@")) cls = "diff-hunk";
        else if (line.startsWith("+") && !line.startsWith("+++")) cls = "diff-add";
        else if (line.startsWith("-") && !line.startsWith("---")) cls = "diff-del";
        return (
          <div key={i} className={`px-2 -mx-2 whitespace-pre ${cls}`}>
            {line || " "}
          </div>
        );
      })}
    </pre>
  );
};
