import { Component } from 'react';

export default class AppErrorBoundary extends Component {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (this.state.failed) {
      return (
        <main className="screen-loading" role="alert">
          <p>ClinicFlow could not display this page.</p>
          <button type="button" onClick={() => window.location.reload()}>Try again</button>
          <a href="/">Return to home</a>
        </main>
      );
    }
    return this.props.children;
  }
}
