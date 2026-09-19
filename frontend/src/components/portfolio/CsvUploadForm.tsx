import { useRef, useState } from "react";
import type { CsvIngestResult } from "../../api/types";
import { Button } from "../ui/Button";

interface CsvUploadFormProps {
  onUpload: (file: File) => Promise<CsvIngestResult>;
}

export function CsvUploadForm({ onUpload }: CsvUploadFormProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [result, setResult] = useState<CsvIngestResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);

  async function handleUpload() {
    const file = inputRef.current?.files?.[0];
    if (!file) return;

    setUploading(true);
    setError(null);
    setResult(null);
    try {
      const outcome = await onUpload(file);
      setResult(outcome);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  }

  return (
    <div className="space-y-3">
      <div className="flex items-center gap-3">
        <input ref={inputRef} type="file" accept=".csv" className="text-sm" />
        <Button onClick={handleUpload} disabled={uploading}>
          {uploading ? "Uploading…" : "Upload Trades CSV"}
        </Button>
      </div>
      {error && <p className="text-sm text-red-600">{error}</p>}
      {result && (
        <div className="text-sm text-slate-600">
          Processed {result.total_rows} row(s): {result.successful} succeeded, {result.failed} failed.
          {result.errors.length > 0 && (
            <ul className="mt-2 list-disc pl-5 text-red-600">
              {result.errors.map((e) => (
                <li key={e.row_number}>
                  Row {e.row_number}: {e.error}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
