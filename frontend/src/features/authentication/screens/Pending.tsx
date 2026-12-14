import { Icon } from "../../../components/common/Icon";
import { StatusBar, Verified } from "../../../components/common/Brand";
import { TopBar } from "../../../components/common/TopBar";

export function Pending({ go }: { go: (s: string) => void }) {
  return (
    <div className="screen">
      <StatusBar />
      <TopBar title="Verification status" onBack={() => go("rider-welcome")} />
      <main className="page pending-page">
        <div className="pending-visual">
          <div>
            <Icon name="shield" size={38} />
          </div>
          <i />
          <i />
        </div>
        <span className="status-pill warning">REVIEW IN PROGRESS</span>
        <h1>Rider verification is not available yet</h1>
        <p className="muted">
          Your rider account was created, but the backend does not yet provide motorcycle onboarding
          or a verification workflow. Your account is not marked as verified.
        </p>
        <div className="checklist">
          <div className="done">
            <span>
              <Icon name="check" />
            </span>
            <div>
              <b>Rider account</b>
              <small>Created</small>
            </div>
          </div>
          <div className="current">
            <span>2</span>
            <div>
              <b>Verification and vehicle onboarding</b>
              <small>Not supported by the current backend</small>
            </div>
          </div>
        </div>
        <div className="support-note">
          <Icon name="help" />
          <span>
            <b>Need help?</b>
            <small>Contact rider support</small>
          </span>
          <Icon name="arrow" />
        </div>
      </main>
    </div>
  );
}
