export interface TreeNode {
  name: string;
  path: string;
  type: 'file' | 'directory';
  size?: number;
  lines?: number;
  ext?: string;
  children?: TreeNode[];
}

export interface ProjectStats {
  fileCount: number;
  pyCount: number;
  totalLines: number;
  totalBytes: number;
  testFiles: number;
}

export interface ProjectTreeResponse {
  rootName: string;
  stats: ProjectStats;
  tree: TreeNode[];
}

export interface FileResponse {
  path: string;
  name: string;
  size: number;
  lines: number;
  content: string;
}

export interface SearchHit {
  path: string;
  line: number;
  snippet: string;
}

export type AppView = 'studio' | 'simulator' | 'architecture' | 'deploy';
export type SimLang = 'en' | 'hi' | 'bn' | 'as';
export type SimRole = 'free' | 'premium' | 'admin';
