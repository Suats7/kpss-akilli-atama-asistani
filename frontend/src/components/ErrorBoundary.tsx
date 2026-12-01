import { Component, type ErrorInfo, type ReactNode } from 'react';

interface ErrorBoundaryProps {
  children: ReactNode;
}

interface ErrorBoundaryState {
  hasError: boolean;
  errorMessage: string;
}

export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  constructor(props: ErrorBoundaryProps) {
    super(props);
    this.state = { hasError: false, errorMessage: '' };
  }

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return {
      hasError: true,
      errorMessage: error?.message || 'Beklenmeyen bir arayüz hatası oluştu.',
    };
  }

  componentDidCatch(error: Error, info: ErrorInfo): void {
    console.error('Arayüz bileşeni yakalanan hata:', error, info);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="app-night-bg min-h-screen px-4 py-12 text-slate-100">
          <main className="glass-surface mx-auto max-w-xl rounded-2xl border border-rose-500/40 p-6 shadow-2xl">
            <h1 className="text-lg font-bold text-rose-200">
              Arayüz yüklenirken beklenmeyen bir hata oluştu
            </h1>
            <p className="mt-2 text-sm text-slate-200">
              Güvenlik ve veri bütünlüğü için işlem durduruldu. Aşağıdaki teknik özet dışında bir
              sorun varsa sayfayı yenileyerek tekrar deneyebilirsiniz.
            </p>
            <p className="mt-3 rounded-lg border border-rose-500/30 bg-rose-950/50 px-3 py-2 font-mono text-xs text-rose-200">
              {this.state.errorMessage}
            </p>
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="mt-4 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-500"
            >
              Sayfayı Yenile
            </button>
          </main>
        </div>
      );
    }
    return this.props.children;
  }
}
