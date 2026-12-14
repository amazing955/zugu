import { Icon } from "../../../components/common/Icon";
import { StatusBar } from "../../../components/common/Brand";
import { RiderBottomNav } from "../../../components/navigation/BottomNav";

export function Earnings({ go }: { go: (s: string) => void }) {
  return (
    <div className="screen with-nav scroll-screen">
      <StatusBar />
      <div className="simple-header">
        <div>
          <span className="eyebrow">YOUR PERFORMANCE</span>
          <h1>Earnings</h1>
        </div>
        <button className="icon-button">
          <Icon name="more" />
        </button>
      </div>
      <main className="page earnings-page">
        <div className="period-tabs">
          <button className="active">Week</button>
          <button>Month</button>
          <button>Year</button>
        </div>
        <div className="earning-total">
          <span>THIS WEEK</span>
          <b>UGX 286,400</b>
          <small>+12.4% from last week</small>
          <div className="bars">
            {[35, 58, 43, 76, 60, 90, 52].map((h, i) => (
              <span key={i}>
                <i style={{ height: `${h}%` }} />
                <em>{["M", "T", "W", "T", "F", "S", "S"][i]}</em>
              </span>
            ))}
          </div>
        </div>
        <div className="earn-breakdown">
          <span>
            <small>Gross fares</small>
            <b>UGX 337,000</b>
          </span>
          <span>
            <small>ZUGU commission (15%)</small>
            <b>- UGX 50,550</b>
          </span>
          <span className="net">
            <small>Your net earnings</small>
            <b>UGX 286,450</b>
          </span>
        </div>
        <div className="section-title">
          <h3>Recent payouts</h3>
          <button>View all</button>
        </div>
        <div className="payout">
          <span>
            <Icon name="wallet" />
          </span>
          <div>
            <b>MTN Mobile Money</b>
            <small>20 May · Completed</small>
          </div>
          <strong>124,500</strong>
        </div>
      </main>
      <RiderBottomNav active="earnings" go={go} />
    </div>
  );
}
