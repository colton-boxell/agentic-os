import { memo } from 'react';

interface MessageBubbleProps {
  role: 'user' | 'agent';
  agentName?: string;
  text: string;
  pending?: boolean;
  error?: boolean;
}

export const MessageBubble = memo(function MessageBubble({
  role,
  agentName,
  text,
  pending,
  error,
}: MessageBubbleProps) {
  if (role === 'user') {
    return (
      <div className="flex justify-end">
        <div
          className={`glass-deep max-w-[75%] px-3 py-2 text-sm font-extralight ${
            error ? 'text-ember-300' : 'text-mercury-100'
          }`}
        >
          {text}
        </div>
      </div>
    );
  }

  // Agent message
  return (
    <div className="flex justify-start">
      <div className="max-w-[80%]">
        {agentName && (
          <div className="label-mercurial mb-1">{agentName}</div>
        )}
        {pending && !text ? (
          <span className="animate-pulse text-mercury-500">routing via hermes…</span>
        ) : (
          <div
            className={`whitespace-pre-wrap break-words text-sm font-extralight leading-relaxed ${
              error ? 'text-ember-300' : 'text-mercury-200'
            }`}
          >
            {text}
          </div>
        )}
      </div>
    </div>
  );
});
