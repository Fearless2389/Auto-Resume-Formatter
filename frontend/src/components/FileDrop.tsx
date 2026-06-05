import { useCallback } from "react";
import { useDropzone } from "react-dropzone";
import { Upload } from "lucide-react";
import { cn } from "@/lib/utils";

interface FileDropProps {
  onFile: (file: File) => void;
  accept?: Record<string, string[]>;
  disabled?: boolean;
  label?: string;
}

export function FileDrop({ onFile, accept, disabled, label }: FileDropProps) {
  const onDrop = useCallback(
    (files: File[]) => {
      if (files[0]) onFile(files[0]);
    },
    [onFile]
  );

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept,
    disabled,
    maxFiles: 1,
  });

  return (
    <div
      {...getRootProps()}
      className={cn(
        "flex flex-col items-center justify-center gap-2 rounded-lg border-2 border-dashed p-8 cursor-pointer transition",
        isDragActive
          ? "border-brand-500 bg-brand-50"
          : "border-slate-300 bg-slate-50 hover:border-slate-400",
        disabled && "opacity-50 pointer-events-none"
      )}
    >
      <input {...getInputProps()} />
      <Upload className="h-6 w-6 text-slate-400" />
      <p className="text-sm text-slate-600 text-center">
        {label ?? "Drop a file here or click to browse"}
      </p>
    </div>
  );
}
