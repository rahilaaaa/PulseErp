import { useEffect, useState } from "react";
import { getHolidays } from "../api";
import type { CompanyHoliday } from "../types";
import { HrmsFeedback, HrmsHeader } from "../components/HrmsUi";

export default function HolidaysPage() {
  const [holidays, setHolidays] = useState<CompanyHoliday[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let current = true;
    getHolidays().then((items) => {
      if (current) setHolidays(items);
    }).catch(() => {
      if (current) setError("Unable to load company holidays.");
    }).finally(() => {
      if (current) setLoading(false);
    });
    return () => { current = false; };
  }, []);

  return <section className="hrms-page">
    <HrmsHeader title="Holidays" />
    <section className="hrms-card">
      {loading ? <HrmsFeedback kind="loading">Loading holidays...</HrmsFeedback>
        : error ? <HrmsFeedback kind="error">{error}</HrmsFeedback>
        : holidays.length ? <ul className="hrms-list">{holidays.map((holiday) =>
            <li key={holiday.id}><span>{holiday.name}</span><time dateTime={holiday.date}>{holiday.date}</time></li>)}</ul>
          : <HrmsFeedback>No company holidays yet.</HrmsFeedback>}
    </section>
  </section>;
}
