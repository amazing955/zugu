import { Icon } from "../../../components/common/Icon";
import { StatusBar } from "../../../components/common/Brand";
import { TopBar } from "../../../components/common/TopBar";
import { Button } from "../../../components/buttons/Button";
import { Map } from "../../../components/maps/Map";

export function Fare({ go }: { go: (s: string) => void }) {
  return (
    <div className="screen scroll-screen">
      <StatusBar />
      <TopBar title="Review your ride" onBack={() => go("destination")} />
      <div className="fare-map">
        <Map route={true} rider={false} />
      </div>
      <main className="fare-sheet">
        <div className="handle" />
        <div className="route-summary">
          <div className="route-dots">
            <i />
            <span />
            <i />
          </div>
          <div>
            <small>PICKUP</small>
            <b>Kitara Road, Hoima</b>
            <small>DESTINATION</small>
            <b>Hoima Regional Referral Hospital</b>
          </div>
        </div>
        <div className="ride-type">
          <div className="bike-circle">
            <Icon name="bike" size={24} />
          </div>
          <div>
            <b>ZUGU Boda</b>
            <span>2 min away · 1 passenger</span>
          </div>
          <div className="price">
            <b>UGX 6,500</b>
            <span>Estimated</span>
          </div>
        </div>
        <div className="estimate-row">
          <span>
            <Icon name="navigation" size={17} /> 4.2 km
          </span>
          <span>
            <Icon name="clock" size={17} /> 12–15 min
          </span>
        </div>
        <div className="payment-row">
          <span className="cash">UGX</span>
          <b>Cash</b>
          <span className="spacer" />
          <span>Change</span>
          <Icon name="arrow" size={16} />
        </div>
        <p className="fineprint">
          Fare may vary slightly due to traffic or route changes. You’ll approve any adjustment.
        </p>
        <Button onClick={() => go("searching")}>Request ZUGU Boda</Button>
      </main>
    </div>
  );
}
