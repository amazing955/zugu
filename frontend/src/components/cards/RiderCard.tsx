import { Avatar, Verified } from "../common/Brand";
import { Icon } from "../common/Icon";

export function RiderCard({ approaching = false }: { approaching?: boolean }) {
  return (
    <div className="rider-card">
      <div className="rider-main">
        <div className="avatar-verified">
          <Avatar size={58} rider />
          <span>
            <Icon name="check" size={12} />
          </span>
        </div>
        <div>
          <div className="rider-name">
            <b>Samuel Kato</b>
            <Verified />
          </div>
          <span className="rating">
            <Icon name="star" size={15} /> 4.9 <i /> 524 trips
          </span>
        </div>
        <button className="icon-button">
          <Icon name="more" />
        </button>
      </div>
      <div className="bike-info">
        <div className="bike-circle small">
          <Icon name="bike" />
        </div>
        <div>
          <b>Bajaj Boxer 150</b>
          <span>Blue motorcycle</span>
        </div>
        <strong>UFX 241K</strong>
      </div>
      {approaching && (
        <div className="arrival">
          <span>
            <i /> ARRIVING IN
          </span>
          <b>3 min</b>
        </div>
      )}
    </div>
  );
}
