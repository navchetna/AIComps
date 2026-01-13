import path from 'path';
import os from 'os';

/**
 * Configuration for file paths
 */

// Use environment variable or fall back to home directory
export const OUTPUTS_DIR = process.env.OUTPUT_DIR || path.join(os.homedir(), 'pdf-results');

export const OUTPUT_TREE_FILENAME = 'output_tree.json';
