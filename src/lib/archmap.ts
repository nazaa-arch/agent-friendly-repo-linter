import { evaluateScan } from "./rules.ts";
import { scanRepository } from "./scanner.ts";
import type { AuditConfig, AuditReport } from "./types.ts";
import { DEFAULT_CONFIG } from "./types.ts";

export function generateArchitectureMap(
  target: string | AuditReport,
  options: { config?: AuditConfig; maxDepth?: number; format?: "markdown" | "json" } = {},
): string {
  const maxDepth = options.maxDepth ?? 3;
  const format = options.format ?? "markdown";
  const report =
    typeof target === "string"
      ? evaluateScan(scanRepository(target, options.config ?? DEFAULT_CONFIG), options.config ?? DEFAULT_CONFIG)
      : target;

  const { scan } = report;
  const langs = Object.entries(scan.languageCounts).sort((a, b) => b[1] - a[1]);

  if (format === "json") {
    return JSON.stringify(
      {
        repoName: scan.repoName,
        score: report.score,
        grade: report.grade,
        languages: Object.fromEntries(langs),
        manifests: scan.manifests,
        agentDocs: scan.agentDocs,
        entrypoints: scan.entrypoints,
        testLocations: scan.testLocations,
        findings: report.findings,
      },
      null,
      2,
    );
  }

  const treeLines = scan.directories
    .filter((d) => d.depth <= maxDepth)
    .map((d) => {
      const indent = d.depth === 0 ? "" : "  ".repeat(d.depth - 1) + "- ";
      const label = d.relPath === "." ? "./" : `${d.relPath.split("/").pop()}/`;
      const hint = d.purposeHint ? ` — ${d.purposeHint}` : "";
      return `${indent}${label} (${d.totalFiles} files, ${d.totalLines}L)${hint}`;
    });

  return [
    `# Architecture Map: ${scan.repoName}`,
    "",
    `> **Agent-Readiness Score:** ${report.score}/100 (Grade ${report.grade}) | **Files:** ${scan.files.length} | **Lines:** ${scan.totalLines}`,
    "",
    `- **Languages:** ${langs.map(([k, v]) => `${k} (${v})`).join(", ") || "None"}`,
    `- **Manifests:** ${scan.manifests.join(", ") || "None"}`,
    `- **Entrypoints:** ${scan.entrypoints.join(", ") || "None"}`,
    `- **Tests:** ${scan.testLocations.join(", ") || "None"}`,
    "",
    "## Directory Map",
    "",
    "```text",
    ...treeLines,
    "```",
    "",
  ].join("\n");
}
