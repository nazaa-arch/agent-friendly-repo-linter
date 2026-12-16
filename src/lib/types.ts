export type Severity = "error" | "warning" | "info";

export interface AuditConfig {
  maxDepth: number;
  maxFilesPerDir: number;
  maxFileLines: number;
  maxFileBytes: number;
  maxBinaryBytes: number;
  ignoreDirs: readonly string[];
  extraIgnores: readonly string[];
}

export interface FileStats {
  relPath: string;
  name: string;
  extension: string;
  sizeBytes: number;
  lineCount: number | null;
  isBinary: boolean;
  depth: number;
  language: string | null;
}

export interface DirectorySummary {
  relPath: string;
  depth: number;
  directFiles: number;
  directSubdirs: number;
  totalFiles: number;
  totalLines: number;
  purposeHint: string | null;
}

export interface RepoScan {
  rootPath: string;
  repoName: string;
  files: FileStats[];
  directories: DirectorySummary[];
  languageCounts: Record<string, number>;
  manifests: string[];
  agentDocs: string[];
  entrypoints: string[];
  testLocations: string[];
  hasReadme: boolean;
  hasGitignore: boolean;
  gitignorePatterns: string[];
  maxObservedDepth: number;
  totalLines: number;
  totalBytes: number;
}

export interface LintFinding {
  ruleId: string;
  severity: Severity;
  category: string;
  message: string;
  path: string;
  recommendation: string;
  penalty: number;
}

export interface AuditReport {
  scan: RepoScan;
  config: AuditConfig;
  findings: LintFinding[];
  score: number;
  grade: string;
}

export const DEFAULT_CONFIG: AuditConfig = {
  maxDepth: 5,
  maxFilesPerDir: 25,
  maxFileLines: 500,
  maxFileBytes: 64 * 1024,
  maxBinaryBytes: 512 * 1024,
  ignoreDirs: [
    ".git",
    ".hg",
    ".svn",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".venv",
    "venv",
    "env",
    "node_modules",
    ".next",
    ".nuxt",
    "dist",
    "build",
    "out",
    "coverage",
    "target",
  ],
  extraIgnores: [],
};
