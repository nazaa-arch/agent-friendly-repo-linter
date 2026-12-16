import fs from "node:fs";
import path from "node:path";
import type {
  AuditConfig,
  DirectorySummary,
  FileStats,
  RepoScan,
} from "./types.ts";
import { DEFAULT_CONFIG } from "./types.ts";

const LANGUAGE_BY_EXT: Record<string, string> = {
  ".py": "Python",
  ".ts": "TypeScript",
  ".tsx": "TypeScript (JSX)",
  ".js": "JavaScript",
  ".jsx": "JavaScript (JSX)",
  ".go": "Go",
  ".rs": "Rust",
  ".java": "Java",
  ".rb": "Ruby",
  ".md": "Markdown",
  ".json": "JSON",
  ".yaml": "YAML",
  ".yml": "YAML",
  ".toml": "TOML",
};

const BINARY_EXTS = new Set([
  ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf",
  ".zip", ".tar", ".gz", ".exe", ".dll", ".so", ".wasm",
  ".pyc", ".sqlite", ".db",
]);

const MANIFEST_NAMES = new Set([
  "pyproject.toml",
  "setup.py",
  "package.json",
  "tsconfig.json",
  "cargo.toml",
  "go.mod",
  "dockerfile",
]);

const AGENT_DOCS = new Set([
  "agents.md",
  "claude.md",
  "gemini.md",
  ".cursorrules",
  ".github/copilot-instructions.md",
  "architecture.md",
  "architecture_map.md",
  "contributing.md",
]);

const ENTRYPOINTS = new Set([
  "__main__.py",
  "main.py",
  "cli.py",
  "app.py",
  "index.ts",
  "main.ts",
  "cli.ts",
  "index.js",
  "main.go",
  "main.rs",
  "page.tsx",
]);

const PURPOSE_HINTS: Record<string, string> = {
  src: "Primary source code",
  lib: "Core library modules",
  app: "Application routes & UI",
  tests: "Automated test suite",
  test: "Automated test suite",
  __tests__: "Automated test suite",
  docs: "Documentation",
  scripts: "Automation scripts",
  config: "Configuration files",
};

function toPosix(relPath: string): string {
  return relPath.split(path.sep).join("/");
}

function loadGitignore(root: string): { hasGitignore: boolean; patterns: string[] } {
  const giPath = path.join(root, ".gitignore");
  if (!fs.existsSync(giPath)) {
    return { hasGitignore: false, patterns: [] };
  }
  const raw = fs.readFileSync(giPath, "utf8");
  const patterns = raw
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter((l) => l.length > 0 && !l.startsWith("#") && !l.startsWith("!"))
    .map((l) => l.replace(/\/+$/, ""));
  return { hasGitignore: true, patterns };
}

function inspectFileContent(filePath: string, ext: string, sizeBytes: number): {
  isBinary: boolean;
  lineCount: number | null;
} {
  if (BINARY_EXTS.has(ext)) {
    return { isBinary: true, lineCount: null };
  }
  if (sizeBytes === 0) {
    return { isBinary: false, lineCount: 0 };
  }
  const buf = fs.readFileSync(filePath);
  const sampleEnd = Math.min(buf.length, 4096);
  for (let i = 0; i < sampleEnd; i += 1) {
    if (buf[i] === 0) {
      return { isBinary: true, lineCount: null };
    }
  }
  const text = buf.toString("utf8");
  const lines = text.length === 0 ? 0 : text.split(/\r?\n/).length;
  return { isBinary: false, lineCount: lines };
}

export function scanRepository(
  rootPath: string,
  config: AuditConfig = DEFAULT_CONFIG,
): RepoScan {
  const root = path.resolve(rootPath);
  if (!fs.existsSync(root) || !fs.statSync(root).isDirectory()) {
    throw new Error(`Invalid repository directory: ${root}`);
  }

  const { hasGitignore, patterns } = loadGitignore(root);
  const ignoreSet = new Set([...config.ignoreDirs, ...config.extraIgnores]);

  const files: FileStats[] = [];
  const directories: DirectorySummary[] = [];
  const languageCounts: Record<string, number> = {};
  const manifests: string[] = [];
  const agentDocs: string[] = [];
  const entrypoints: string[] = [];
  const testLocations: string[] = [];

  const dirTotals = new Map<string, { files: number; lines: number }>();
  const dirMeta = new Map<string, { depth: number; directFiles: number; directSubdirs: number }>();

  let maxObservedDepth = 0;
  let totalLines = 0;
  let totalBytes = 0;

  function walk(currentAbs: string, relDir: string, depth: number): void {
    const entries = fs.readdirSync(currentAbs, { withFileTypes: true });
    entries.sort((a, b) => a.name.localeCompare(b.name));

    const subdirs = entries.filter((e) => e.isDirectory() && !e.isSymbolicLink() && !ignoreSet.has(e.name));
    const regularFiles = entries.filter((e) => e.isFile() && !ignoreSet.has(e.name));

    dirMeta.set(relDir, {
      depth,
      directFiles: regularFiles.length,
      directSubdirs: subdirs.length,
    });
    if (!dirTotals.has(relDir)) {
      dirTotals.set(relDir, { files: 0, lines: 0 });
    }

    if (
      relDir !== "." &&
      relDir.split("/").some((p) => ["tests", "test", "__tests__", "spec"].includes(p.toLowerCase())) &&
      !testLocations.includes(relDir)
    ) {
      testLocations.push(relDir);
    }

    for (const fileEntry of regularFiles) {
      const absFile = path.join(currentAbs, fileEntry.name);
      const relFile = relDir === "." ? fileEntry.name : `${relDir}/${fileEntry.name}`;
      const fileDepth = depth + 1;
      if (fileDepth > maxObservedDepth) {
        maxObservedDepth = fileDepth;
      }

      const stat = fs.statSync(absFile);
      const ext = path.extname(fileEntry.name).toLowerCase();
      const { isBinary, lineCount } = inspectFileContent(absFile, ext, stat.size);
      const language = LANGUAGE_BY_EXT[ext] ?? null;

      files.push({
        relPath: relFile,
        name: fileEntry.name,
        extension: ext,
        sizeBytes: stat.size,
        lineCount,
        isBinary,
        depth: fileDepth,
        language,
      });

      totalBytes += stat.size;
      if (lineCount !== null) {
        totalLines += lineCount;
      }
      if (language) {
        languageCounts[language] = (languageCounts[language] ?? 0) + 1;
      }

      const lowerName = fileEntry.name.toLowerCase();
      const lowerRel = toPosix(relFile).toLowerCase();

      if (MANIFEST_NAMES.has(lowerName) && depth <= 1) {
        manifests.push(relFile);
      }
      if (AGENT_DOCS.has(lowerRel) || (relDir === "." && AGENT_DOCS.has(lowerName))) {
        agentDocs.push(relFile);
      }
      if (ENTRYPOINTS.has(lowerName) && depth <= 2) {
        entrypoints.push(relFile);
      }
      if (
        (lowerName.startsWith("test_") ||
          lowerName.endsWith("_test.py") ||
          lowerName.includes(".test.") ||
          lowerName.includes(".spec.")) &&
        !testLocations.includes(relDir)
      ) {
        testLocations.push(relDir);
      }

      const ancestors = ["."];
      if (relDir !== ".") {
        const parts = relDir.split("/");
        for (let i = 1; i <= parts.length; i += 1) {
          ancestors.push(parts.slice(0, i).join("/"));
        }
      }
      for (const anc of ancestors) {
        const cur = dirTotals.get(anc) ?? { files: 0, lines: 0 };
        cur.files += 1;
        if (lineCount !== null) {
          cur.lines += lineCount;
        }
        dirTotals.set(anc, cur);
      }
    }

    for (const dirEntry of subdirs) {
      const nextRel = relDir === "." ? dirEntry.name : `${relDir}/${dirEntry.name}`;
      walk(path.join(currentAbs, dirEntry.name), nextRel, depth + 1);
    }
  }

  walk(root, ".", 0);

  for (const relDir of [...dirMeta.keys()].sort()) {
    const meta = dirMeta.get(relDir)!;
    const totals = dirTotals.get(relDir) ?? { files: 0, lines: 0 };
    const leaf = relDir === "." ? path.basename(root) : relDir.split("/").pop()!;
    directories.push({
      relPath: relDir,
      depth: meta.depth,
      directFiles: meta.directFiles,
      directSubdirs: meta.directSubdirs,
      totalFiles: totals.files,
      totalLines: totals.lines,
      purposeHint: relDir === "." ? "Repository root" : (PURPOSE_HINTS[leaf.toLowerCase()] ?? null),
    });
  }

  const hasReadme = files.some(
    (f) => f.depth === 1 && ["readme.md", "readme.rst", "readme.txt", "readme"].includes(f.name.toLowerCase()),
  );

  return {
    rootPath: root,
    repoName: path.basename(root),
    files,
    directories,
    languageCounts,
    manifests,
    agentDocs,
    entrypoints,
    testLocations,
    hasReadme,
    hasGitignore,
    gitignorePatterns: patterns,
    maxObservedDepth,
    totalLines,
    totalBytes,
  };
}
