import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { Clock } from "lucide-react";
import type { RecentPlace } from "../../api";
import { useRecentPlaces } from "../../hooks";
import { Skeleton } from "../Skeleton";
import { EmptyState } from "../EmptyState";
import styles from "./RecentPlaces.module.css";

interface RecentPlacesProps {
  onPlaceClick?: (place: RecentPlace) => void;
}

export function RecentPlaces({ onPlaceClick }: RecentPlacesProps) {
  const { t } = useTranslation();
  const { places, isLoading, error, fetchPlaces } = useRecentPlaces();

  useEffect(() => {
    fetchPlaces(10); // Fetch last 10 recent places
  }, [fetchPlaces]);

  if (isLoading) {
    return (
      <div className={styles.container}>
        <div className={styles.header}>
          <Clock size={18} className={styles.headerIcon} />
          <h3 className={styles.title}>{t("menu.recentPlaces")}</h3>
        </div>
        <div className={styles.list}>
          {[...Array(3)].map((_, i) => (
            <div key={i} className={styles.skeletonItem}>
              <Skeleton width="100%" height="40px" />
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className={styles.container}>
        <div className={styles.header}>
          <Clock size={18} className={styles.headerIcon} />
          <h3 className={styles.title}>{t("menu.recentPlaces")}</h3>
        </div>
        <EmptyState title={t("menu.recentPlacesError")} />
      </div>
    );
  }

  if (places.length === 0) {
    return (
      <div className={styles.container}>
        <div className={styles.header}>
          <Clock size={18} className={styles.headerIcon} />
          <h3 className={styles.title}>{t("menu.recentPlaces")}</h3>
        </div>
        <EmptyState title={t("menu.noRecentPlaces")} />
      </div>
    );
  }

  return (
    <div className={styles.container}>
      <div className={styles.header}>
        <Clock size={18} className={styles.headerIcon} />
        <h3 className={styles.title}>{t("menu.recentPlaces")}</h3>
      </div>
      <ul className={styles.list}>
        {places.map((place) => {
          const firstLetter = place.place_name.charAt(0).toUpperCase();
          const placeholderUrl = `https://placehold.co/40x40/000000/FFFFFF/svg?text=${encodeURIComponent(firstLetter)}`;

          return (
            <li
              key={place.place_id}
              className={`${styles.item} ${onPlaceClick ? styles.clickable : ""}`}
              onClick={() => onPlaceClick?.(place)}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  onPlaceClick?.(place);
                }
              }}
              tabIndex={onPlaceClick ? 0 : undefined}
              role={onPlaceClick ? "button" : undefined}
            >
              <img
                src={place.thumbnail_url || placeholderUrl}
                alt={place.place_name}
                className={styles.thumbnail}
                onError={(e) => {
                  const target = e.target as HTMLImageElement;
                  target.src = placeholderUrl;
                }}
              />
              <span className={styles.placeName}>{place.place_name}</span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
