import { scanRepository } from "./scanner.ts";
import type { AuditConfig, AuditReport, LintFinding, RepoScan } from "./types.ts";
import { DEFAULT_CONFIG } from "./types.ts";

const DUMPING_NAMES = new Set(["misc", "temp", "tmp", "stuff", "old", "backup", "junk", "scratch"]);
const SOURCE_EXTS = new Set([".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".java", ".rb"]);

function computeGrade(score: number): string {
  if (score >= 90) return "A";
  if (score >= 80) return "B";
  if (score >= 70) return "C";
  if (score >= 60) return "D";
  return "F";
}

export function evaluateScan(
  scan: RepoScan,
  config: AuditConfig = DEFAULT_CONFIG,
): AuditReport {
  const findings: LintFinding[] = [];

  if (scan.files.length === 0) {
    findings.push({
      ruleId: "ARL000",
      severity: "error",
      category: "structure",
      message: "Repository contains no scannable files.",
      path: ".",
      recommendation: "Add source files, a README.md, and project manifests.",
      penalty: 40,
    });
  }

  if (!scan.hasReadme) {
    findings.push({
      ruleId: "ARL001",
      severity: "error",
      category: "documentation",
      message: "Missing root README.md file.",
      path: "README.md",
      recommendation: "Add a concise README.md documenting setup, test commands, and architecture.",
      penalty: 15,
    });
  }

  if (scan.agentDocs.length === 0) {
    findings.push({
      ruleId: "ARL002",
      severity: "warning",
      category: "agent-context",
      message: "No AI agent instruction or architecture guide found (e.g. AGENTS.md, CLAUDE.md).",
      path: "AGENTS.md",
      recommendation: "Create AGENTS.md or ARCHITECTURE_MAP.md with conventions and verification steps.",
      penalty: 10,
    });
  }

  if (!scan.hasGitignore) {
    findings.push({
      ruleId: "ARL003",
      severity: "warning",
      category: "hygiene",
      message: "Missing .gitignore file.",
      path: ".gitignore",
      recommendation: "Add .gitignore so build artifacts and caches do not clutter agent searches.",
      penalty: 10,
    });
  }

  if (scan.files.length > 0 && scan.testLocations.length === 0) {
    findings.push({
      ruleId: "ARL004",
      severity: "warning",
      category: "verification",
      message: "No tests directory or test files detected.",
      path: "tests",
      recommendation: "Add automated tests so coding agents can self-verify changes.",
      penalty: 10,
    });
  }

  const deepDirs = scan.directories.filter((d) => d.depth > config.maxDepth);
  if (deepDirs.length > 0) {
    const deepest = deepDirs.reduce((a, b) => (a.depth >= b.depth ? a : b));
    findings.push({
      ruleId: "ARL005",
      severity: "warning",
      category: "hierarchy",
      message: `${deepDirs.length} directories exceed max depth ${config.maxDepth} (deepest: ${deepest.relPath}).`,
      path: deepest.relPath,
      recommendation: `Flatten nested folders to <= ${config.maxDepth} levels.`,
      penalty: Math.min(15, 5 + 2 * deepDirs.length),
    });
  }

  for (const dir of scan.directories.filter((d) => d.directFiles > config.maxFilesPerDir).slice(0, 5)) {
    findings.push({
      ruleId: "ARL006",
      severity: "warning",
      category: "modularity",
      message: `Directory '${dir.relPath}' contains ${dir.directFiles} direct files (limit: ${config.maxFilesPerDir}).`,
      path: dir.relPath,
      recommendation: "Split overcrowded directories into cohesive modules.",
      penalty: 6,
    });
  }

  const oversized = scan.files
    .filter(
      (f) =>
        !f.isBinary &&
        SOURCE_EXTS.has(f.extension) &&
        ((f.lineCount !== null && f.lineCount > config.maxFileLines) || f.sizeBytes > config.maxFileBytes),
    )
    .sort((a, b) => (b.lineCount ?? 0) - (a.lineCount ?? 0))
    .slice(0, 5);

  for (const file of oversized) {
    findings.push({
      ruleId: "ARL007",
      severity: "warning",
      category: "context-budget",
      message: `Oversized source file '${file.relPath}' (${file.lineCount ?? file.sizeBytes} lines/bytes).`,
      path: file.relPath,
      recommendation: "Split large source files into smaller single-responsibility modules.",
      penalty: 5,
    });
  }

  for (const dir of scan.directories) {
    if (dir.relPath === ".") continue;
    const leaf = dir.relPath.split("/").pop()!;
    if (DUMPING_NAMES.has(leaf.toLowerCase()) || leaf.includes(" ")) {
      findings.push({
        ruleId: "ARL008",
        severity: "warning",
        category: "naming",
        message: `Ambiguous or space-containing directory name '${dir.relPath}'.`,
        path: dir.relPath,
        recommendation: "Rename to a descriptive kebab-case or snake_case domain name.",
        penalty: 4,
      });
    }
  }

  if (scan.files.length > 0 && scan.manifests.length === 0) {
    findings.push({
      ruleId: "ARL009",
      severity: "info",
      category: "discoverability",
      message: "No standard project manifest found.",
      path: ".",
      recommendation: "Add pyproject.toml, package.json, Cargo.toml, or go.mod.",
      penalty: 5,
    });
  }

  const penalty = findings.reduce((sum, f) => sum + f.penalty, 0);
  const score = Math.max(0, Math.min(100, 100 - penalty));

  return {
    scan,
    config,
    findings,
    score,
    grade: computeGrade(score),
  };
}

export function auditRepository(
  rootPath: string,
  config: AuditConfig = DEFAULT_CONFIG,
): AuditReport {
  const scan = scanRepository(rootPath, config);
  return evaluateScan(scan, config);
}
