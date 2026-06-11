import { ChangeEvent, DragEvent, useRef, useState } from "react";

interface Props {
  file: File | null;
  onFile: (file: File | null) => void;
}

export default function UploadPanel({ file, onFile }: Props) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  const selectFile = (event: ChangeEvent<HTMLInputElement>) => {
    onFile(event.target.files?.[0] || null);
  };

  const drop = (event: DragEvent) => {
    event.preventDefault();
    setDragging(false);
    onFile(event.dataTransfer.files?.[0] || null);
  };

  return (
    <div
      className={`dropzone ${dragging ? "dragging" : ""}`}
      onDragEnter={() => setDragging(true)}
      onDragLeave={() => setDragging(false)}
      onDragOver={(event) => event.preventDefault()}
      onDrop={drop}
      onClick={() => inputRef.current?.click()}
    >
      <input
        ref={inputRef}
        type="file"
        accept=".pdf,.docx,.txt,.md"
        onChange={selectFile}
        hidden
      />
      <div className="upload-icon">{file ? "OK" : "↑"}</div>
      {file ? (
        <>
          <strong>{file.name}</strong>
          <span>{(file.size / 1024).toFixed(1)} KB · 点击重新选择</span>
        </>
      ) : (
        <>
          <strong>拖拽文档到这里，或点击选择</strong>
          <span>支持 PDF、DOCX、TXT、Markdown，单次上传一个文件</span>
        </>
      )}
    </div>
  );
}
