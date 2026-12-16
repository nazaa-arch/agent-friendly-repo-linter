import { generateArchitectureMap } from "./lib/archmap.ts";
import { auditRepository } from "./lib/rules.ts";
import { DEFAULT_CONFIG } from "./lib/types.ts";

const args = process.argv.slice(2);
const command = args[0] ?? "audit";
const targetPath = args[1] ?? ".";

if (command === "map") {
  const format = args.includes("--json") ? "json" : "markdown";
  console.log(generateArchitectureMap(targetPath, { format }));
} else if (command === "audit") {
  const report = auditRepository(targetPath, DEFAULT_CONFIG);
  if (args.includes("--json")) {
    console.log(JSON.stringify(report, null, 2));
  } else {
    console.log(`Agent-Friendly Repo Linter (TS) :: ${report.scan.repoName}`);
    console.log(`Score: ${report.score}/100 (Grade ${report.grade})`);
    console.log(`Files: ${report.scan.files.length}, Lines: ${report.scan.totalLines}`);
    for (const f of report.findings) {
      console.log(`  [${f.severity.toUpperCase()}] ${f.ruleId} (${f.path}): ${f.message}`);
    }
  }
} else {
  console.error("Usage: node src/cli.ts <audit|map> [path] [--json]");
  process.exit(2);
}
