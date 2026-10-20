"use client";

import React, { useState } from "react";
import { UploadCloud, File, AlertCircle, CheckCircle2, ShieldCheck, Play, X, Loader2 } from "lucide-react";
import { api } from "@/lib/api";

interface EvidenceUploadModalProps {
  caseId: string;
  onClose: () => void;
  onUploaded: () => void;
}

export default function EvidenceUploadModal({
  caseId,
  onClose,
  onUploaded,
}: EvidenceUploadModalProps) {
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [processing, setProcessing] = useState(false);
  const [uploadedEvidence, setUploadedEvidence] = useState<any | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [integrityStatus, setIntegrityStatus] = useState<any | null>(null);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      setFile(e.target.files[0]);
      setError(null);
    }
  };

  const handleUpload = async () => {
    if (!file) return;
    setUploading(true);
    setError(null);

    try {
      const res = await api.uploadEvidence(caseId, file);
      setUploadedEvidence(res);
      onUploaded();
    } catch (err: any) {
      setError(err.message || "Failed to upload evidence file.");
    } finally {
      setUploading(false);
    }
  };

  const handleVerifyIntegrity = async () => {
    if (!uploadedEvidence) return;
    try {
      const res = await api.verifyIntegrity(uploadedEvidence.id);
      setIntegrityStatus(res);
    } catch (err: any) {
      setError(err.message || "Integrity verification failed.");
    }
  };

  const handleProcessNLP = async () => {
    if (!uploadedEvidence) return;
    setProcessing(true);
    setError(null);
    try {
      await api.processEvidence(uploadedEvidence.id);
      onUploaded();
      onClose();
    } catch (err: any) {
      setError(err.message || "NLP Processing failed.");
    } finally {
      setProcessing(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/40 backdrop-blur-sm animate-in fade-in duration-150">
      <div className="relative w-full max-w-lg bg-white dark:bg-gray-900 rounded-3xl shadow-2xl border border-gray-200 dark:border-gray-800 overflow-hidden flex flex-col">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-gray-100 dark:border-gray-800">
          <div className="flex items-center space-x-2">
            <div className="p-2 rounded-xl bg-blue-50 text-blue-600 dark:bg-blue-950 dark:text-blue-400">
              <UploadCloud className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-base font-semibold text-gray-900 dark:text-white">
                Intake Digital Evidence
              </h3>
              <p className="text-xs text-gray-500 dark:text-gray-400">
                Secure upload & automated SHA-256 fingerprinting
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-full text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 hover:bg-gray-100 dark:hover:bg-gray-800 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content */}
        <div className="p-6 space-y-4">
          {error && (
            <div className="p-3 rounded-xl bg-red-50 dark:bg-red-950/40 border border-red-200 dark:border-red-900 flex items-start space-x-2 text-xs text-red-600 dark:text-red-400">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          {!uploadedEvidence ? (
            <div>
              <label
                htmlFor="file-upload"
                className="flex flex-col items-center justify-center p-8 border-2 border-dashed border-gray-300 dark:border-gray-700 hover:border-blue-500 rounded-2xl cursor-pointer bg-gray-50/50 dark:bg-gray-800/30 hover:bg-blue-50/20 transition-all"
              >
                <UploadCloud className="w-10 h-10 text-gray-400 mb-2" />
                <span className="text-sm font-semibold text-gray-700 dark:text-gray-300">
                  {file ? file.name : "Choose or drag digital evidence file"}
                </span>
                <span className="text-xs text-gray-400 mt-1">
                  Supported formats: PDF, TXT, EML, CSV, DOCX (Max 20MB)
                </span>
                <input
                  id="file-upload"
                  type="file"
                  onChange={handleFileChange}
                  className="hidden"
                />
              </label>

              {file && (
                <div className="mt-3 flex items-center justify-between text-xs text-gray-600 dark:text-gray-400 p-2.5 rounded-xl bg-gray-100 dark:bg-gray-800">
                  <span className="truncate max-w-xs">{file.name}</span>
                  <span className="font-mono">{(file.size / 1024).toFixed(1)} KB</span>
                </div>
              )}
            </div>
          ) : (
            <div className="space-y-4">
              <div className="p-4 rounded-2xl bg-emerald-50/60 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-800 text-xs space-y-2">
                <div className="flex items-center space-x-2 text-emerald-700 dark:text-emerald-300 font-semibold">
                  <CheckCircle2 className="w-4 h-4" />
                  <span>Evidence Ingested Successfully</span>
                </div>
                <div className="font-mono text-[11px] text-gray-700 dark:text-gray-300 space-y-1">
                  <p><b>File:</b> {uploadedEvidence.original_name}</p>
                  <p className="break-all"><b>SHA-256:</b> {uploadedEvidence.sha256}</p>
                </div>
              </div>

              {/* Integrity check status */}
              {integrityStatus && (
                <div className="p-3 rounded-xl bg-gray-50 dark:bg-gray-800 border border-gray-200 dark:border-gray-700 text-xs">
                  <div className="flex items-center space-x-2 text-blue-600 dark:text-blue-400 font-medium">
                    <ShieldCheck className="w-4 h-4" />
                    <span>Integrity Verified: Consistent with Recorded Digest</span>
                  </div>
                  <p className="text-[10px] text-gray-400 mt-1">
                    {integrityStatus.note}
                  </p>
                </div>
              )}

              <div className="flex flex-col gap-2 pt-2">
                <button
                  onClick={handleVerifyIntegrity}
                  className="w-full py-2 text-xs font-semibold text-gray-700 dark:text-gray-300 bg-gray-100 dark:bg-gray-800 hover:bg-gray-200 dark:hover:bg-gray-700 rounded-xl transition-colors flex items-center justify-center space-x-1.5"
                >
                  <ShieldCheck className="w-4 h-4 text-emerald-600" />
                  <span>Verify Stored Hash Integrity</span>
                </button>

                <button
                  onClick={handleProcessNLP}
                  disabled={processing}
                  className="w-full py-2.5 text-xs font-semibold text-white bg-blue-600 hover:bg-blue-700 rounded-xl transition-colors flex items-center justify-center space-x-1.5 shadow-sm disabled:opacity-50"
                >
                  {processing ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      <span>Extracting Entities & Events with NLP...</span>
                    </>
                  ) : (
                    <>
                      <Play className="w-4 h-4 fill-white" />
                      <span>Run NLP Extraction & Timeline Generation</span>
                    </>
                  )}
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Footer */}
        {!uploadedEvidence && (
          <div className="px-6 py-4 border-t border-gray-100 dark:border-gray-800 bg-gray-50/50 dark:bg-gray-900/50 flex justify-end space-x-2">
            <button
              onClick={onClose}
              className="px-4 py-2 text-xs font-semibold text-gray-700 dark:text-gray-300 bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 rounded-full hover:bg-gray-50 transition-colors"
            >
              Cancel
            </button>
            <button
              onClick={handleUpload}
              disabled={!file || uploading}
              className="px-5 py-2 text-xs font-semibold text-white bg-blue-600 hover:bg-blue-700 rounded-full transition-colors shadow-sm disabled:opacity-50 flex items-center space-x-1.5"
            >
              {uploading && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
              <span>{uploading ? "Uploading..." : "Upload Evidence"}</span>
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
