"use client";

import React from "react";

interface State {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends React.Component<{ children: React.ReactNode }, State> {
  constructor(props: { children: React.ReactNode }) {
    super(props);
    this.state = { hasError: false, message: "" };
  }

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, message: error.message };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="p-6 rounded-xl border border-red-200 bg-red-50 dark:bg-red-950/30 text-sm space-y-2">
          <div className="font-semibold text-red-600">Something went wrong in this view</div>
          <p className="text-xs text-[var(--muted)]">{this.state.message}</p>
          <button
            onClick={() => this.setState({ hasError: false, message: "" })}
            className="px-3 py-1.5 rounded bg-[#4F46E5] text-white text-xs"
          >
            Recover
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
