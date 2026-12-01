import React, { useEffect, useRef } from 'react';
import { KIND_COLORS, LOG_COLORS, type LogEntry } from '../types';

export interface ConsoleLogProps {
  entries: LogEntry[];
}

export const ConsoleLog: React.FC<ConsoleLogProps> = ({ entries }) => {
  const logBoxRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    logBoxRef.current?.scrollTo({ top: logBoxRef.current.scrollHeight });
  }, [entries]);

  return (
    <div
      ref={logBoxRef}
      style={{
        background: '#1e1e1e',
        color: '#ccc',
        fontFamily: 'Consolas, Menlo, monospace',
        fontSize: 12.5,
        lineHeight: 1.55,
        borderRadius: 8,
        padding: 16,
        height: 480,
        overflow: 'auto',
        whiteSpace: 'pre-wrap',
        wordBreak: 'break-word',
      }}
    >
      {entries.length === 0 && (
        <span style={{ color: '#777' }}>
          Лог пуст. Выбери героев и доску, нажми «Сетап игры». Затем командуй: help
        </span>
      )}
      {entries.map((e) => (
        <div key={e.id} style={{ color: KIND_COLORS[e.kind] || LOG_COLORS[e.src] || '#ccc' }}>
          {e.kind === 'block' ? (
            <div
              style={{
                color: '#b0bec5',
                margin: '4px 0 8px 0',
                padding: '6px 10px',
                background: '#252526',
                borderLeft: '3px solid #444',
                borderRadius: 4,
              }}
            >
              {e.text}
            </div>
          ) : (
            <span>
              <span style={{ color: '#666' }}>[{e.ts}]</span>{' '}
              <span style={{ color: LOG_COLORS[e.src], fontWeight: 600 }}>[{e.src}]</span> {e.text}
            </span>
          )}
        </div>
      ))}
    </div>
  );
};
