import { Icon } from "../../../components/common/Icon";
import { StatusBar, Verified } from "../../../components/common/Brand";
import { Button } from "../../../components/buttons/Button";
import { BottomNav } from "../../../components/navigation/BottomNav";

export function Wallet({ go }: { go: (s: string) => void }) {
  return (
    <div className="screen with-nav scroll-screen">
      <StatusBar />
      <div className="simple-header">
        <div>
          <span className="eyebrow">YOUR MONEY</span>
          <h1>Wallet</h1>
        </div>
        <button className="icon-button">
          <Icon name="more" />
        </button>
      </div>
      <main className="page wallet-page">
        <div className="balance-card">
          <span>Available balance</span>
          <b>UGX 42,800</b>
          <small>Updated just now</small>
          <div>
            <Button>Add money</Button>
            <button className="round-action">
              <Icon name="trips" /> History
            </button>
          </div>
        </div>
        <div className="section-title">
          <h3>Payment methods</h3>
          <button>Manage</button>
        </div>
        <div className="money-method">
          <span className="mtn">MTN</span>
          <div>
            <b>Mobile Money</b>
            <small>+256 772 ••• 196</small>
          </div>
          <Verified>Primary</Verified>
        </div>
        <div className="money-method">
          <span className="airtel">airtel</span>
          <div>
            <b>Airtel Money</b>
            <small>Add your Airtel number</small>
          </div>
          <Icon name="arrow" />
        </div>
        <div className="section-title">
          <h3>Recent transactions</h3>
          <button>See all</button>
        </div>
        <div className="transaction">
          <span className="tx-icon">
            <Icon name="bike" />
          </span>
          <div>
            <b>Trip payment</b>
            <small>Today · Hoima Hospital</small>
          </div>
          <strong>-6,500</strong>
        </div>
        <div className="transaction">
          <span className="tx-icon in">
            <Icon name="wallet" />
          </span>
          <div>
            <b>Wallet top up</b>
            <small>17 May · MTN MoMo</small>
          </div>
          <strong className="green">+20,000</strong>
        </div>
      </main>
      <BottomNav active="wallet" go={go} />
    </div>
  );
}
