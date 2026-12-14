import React from "react";
import { Icon } from "../common/Icon";

export function Map({
  route = false,
  rider = true,
  children,
}: {
  route?: boolean;
  rider?: boolean;
  children?: React.ReactNode;
}) {
  return (
    <div className="map">
      <div className="map-label hospital">
        Hoima Regional
        <br />
        Hospital
      </div>
      <div className="map-label market">
        Hoima Central
        <br />
        Market
      </div>
      <div className="map-label road">Main Street</div>
      {route && (
        <svg className="route" viewBox="0 0 390 430" preserveAspectRatio="none">
          <path d="M72 346 C130 290, 105 206, 188 198 S260 142, 316 76" />
        </svg>
      )}
      <div className="location-dot" />
      {rider && (
        <>
          <div className="bike-marker one">
            <Icon name="bike" size={17} />
          </div>
          <div className="bike-marker two">
            <Icon name="bike" size={17} />
          </div>
          <div className="bike-marker three">
            <Icon name="bike" size={17} />
          </div>
        </>
      )}
      {children}
    </div>
  );
}
