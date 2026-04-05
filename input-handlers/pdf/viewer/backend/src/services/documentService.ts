import fs from 'fs/promises';
import path from 'path';
import { ObjectId } from 'mongodb';
import { OUTPUTS_DIR, OUTPUT_TREE_FILENAME } from '../config/paths';
import { DocumentMetadata, DocumentStructure } from '../types/document';
import { DocumentModel } from '../models/Document';
import { UserGroupModel } from '../models/UserGroup';

/**
 * Service for handling document operations
 */
export class DocumentService {
  /**
   * Get all available documents from the outputs directory
   * Filtered by user's group permissions
   */
  async getAllDocuments(userGroupIds: ObjectId[]): Promise<DocumentMetadata[]> {
    try {
      const entries = await fs.readdir(OUTPUTS_DIR, { withFileTypes: true });
      const folderNames = entries.filter(e => e.isDirectory()).map(e => e.name);

      // Auto-register any new folders not yet in the database
      await this.autoRegisterNewFolders(folderNames);

      // Get documents user has access to from database
      const accessibleDocs = await DocumentModel.findByGroupIds(userGroupIds);
      const accessibleDocIds = new Set(accessibleDocs.map(doc => doc.documentId));
      
      const documents: DocumentMetadata[] = [];
      
      for (const folderName of folderNames) {
        if (accessibleDocIds.has(folderName)) {
          const docPath = path.join(OUTPUTS_DIR, folderName);
          const outputTreePath = path.join(docPath, OUTPUT_TREE_FILENAME);
          
          // Check if output_tree.json exists
          let hasOutputTree = false;
          try {
            await fs.access(outputTreePath);
            hasOutputTree = true;
          } catch {
            // File doesn't exist
            hasOutputTree = false;
          }
          
          documents.push({
            id: folderName,
            name: folderName,
            path: docPath,
            hasOutputTree,
          });
        }
      }
      
      return documents;
    } catch (error) {
      console.error('Error reading documents directory:', error);
      throw new Error('Failed to read documents directory');
    }
  }

  /**
   * Auto-register folders on disk that are not yet in the database.
   * Grants admin group access automatically.
   */
  private async autoRegisterNewFolders(folderNames: string[]): Promise<void> {
    const existingDocs = await DocumentModel.findAll();
    const existingDocIds = new Set(existingDocs.map(d => d.documentId));

    const newFolders = folderNames.filter(f => !existingDocIds.has(f));
    if (newFolders.length === 0) return;

    const adminGroup = await UserGroupModel.findByName('admin');
    if (!adminGroup || !adminGroup._id) return;

    for (const folderName of newFolders) {
      try {
        await DocumentModel.create({
          documentId: folderName,
          name: folderName,
          filePath: path.join(OUTPUTS_DIR, folderName),
          permissions: [{ groupId: adminGroup._id }],
          metadata: {},
          isActive: true,
          createdAt: new Date(),
          updatedAt: new Date(),
        });
        console.log(`[AutoRegister] Registered new document: ${folderName}`);
      } catch (err) {
        const msg = err instanceof Error ? err.message : String(err);
        if (!msg.includes('duplicate key')) {
          console.error(`[AutoRegister] Error registering ${folderName}:`, msg);
        }
      }
    }
  }

  /**
   * Check if user has access to a document
   */
  async checkAccess(documentId: string, userGroupIds: ObjectId[]): Promise<boolean> {
    return await DocumentModel.hasAccess(documentId, userGroupIds);
  }

  /**
   * Get a specific document's output_tree.json
   * Requires user to have permission
   */
  async getDocumentById(documentId: string, userGroupIds: ObjectId[]): Promise<DocumentStructure> {
    try {
      // Check permissions first
      const hasAccess = await this.checkAccess(documentId, userGroupIds);
      if (!hasAccess) {
        throw new Error('Access denied: You do not have permission to view this document');
      }

      const outputTreePath = path.join(OUTPUTS_DIR, documentId, OUTPUT_TREE_FILENAME);
      
      // Check if the file exists
      try {
        await fs.access(outputTreePath);
      } catch {
        throw new Error(`Document with id "${documentId}" not found or missing output_tree.json`);
      }
      
      // Read and parse the JSON file
      const fileContent = await fs.readFile(outputTreePath, 'utf-8');
      const documentStructure: DocumentStructure = JSON.parse(fileContent);
      
      return documentStructure;
    } catch (error) {
      if (error instanceof Error) {
        throw error;
      }
      console.error('Error reading document:', error);
      throw new Error('Failed to read document');
    }
  }

  /**
   * Check if a document exists
   */
  async documentExists(documentId: string): Promise<boolean> {
    try {
      const docPath = path.join(OUTPUTS_DIR, documentId);
      const stats = await fs.stat(docPath);
      return stats.isDirectory();
    } catch {
      return false;
    }
  }

  /**
   * Get all images for a specific document
   * Requires user to have permission
   */
  async getDocumentImages(documentId: string, userGroupIds: ObjectId[]): Promise<string[]> {
    try {
      // Check permissions first
      const hasAccess = await this.checkAccess(documentId, userGroupIds);
      if (!hasAccess) {
        throw new Error('Access denied: You do not have permission to view this document');
      }

      const docPath = path.join(OUTPUTS_DIR, documentId);
      
      // Check if the directory exists
      try {
        await fs.access(docPath);
      } catch {
        throw new Error(`Document with id "${documentId}" not found`);
      }
      
      // Recursively find all image files and return paths relative to docPath
      const imageExtensions = new Set(['.jpeg', '.jpg', '.png']);
      const images: string[] = [];

      const walk = async (dir: string): Promise<void> => {
        const entries = await fs.readdir(dir, { withFileTypes: true });
        for (const entry of entries) {
          const fullPath = path.join(dir, entry.name);
          if (entry.isDirectory()) {
            await walk(fullPath);
          } else if (entry.isFile() && imageExtensions.has(path.extname(entry.name).toLowerCase())) {
            images.push(path.relative(docPath, fullPath));
          }
        }
      };

      await walk(docPath);
      images.sort();
      
      return images;
    } catch (error) {
      if (error instanceof Error) {
        throw error;
      }
      console.error('Error reading document images:', error);
      throw new Error('Failed to read document images');
    }
  }

}

export const documentService = new DocumentService();
