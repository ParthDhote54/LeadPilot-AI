import { useEffect, useState } from 'react';

export const pages = {
  Overview: '/',
  'Lead CRM': '/leads',
  'Workflow explorer': '/workflow',
  Conversations: '/conversations',
  'Human review': '/review',
  'Evaluation studio': '/evaluation',
  'Reliability lab': '/reliability',
} as const;

export type View = keyof typeof pages;

const tabs = {
  Decision: '',
  'Workflow timeline': '/timeline',
  'Activity & booking': '/activity',
  'What-if': '/what-if',
} as const;

export type LeadTab = keyof typeof tabs;
export const leadTabs = Object.keys(tabs) as LeadTab[];

export function leadLink(id: string, tab: LeadTab = 'Decision', workflow = false) {
  const suffix = workflow && tab === 'Decision' ? '/decision' : tabs[tab];
  return (workflow ? pages['Workflow explorer'] : pages['Lead CRM']) + '/' + encodeURIComponent(id) + suffix;
}

function locationState() {
  const path = window.location.pathname.replace(/\/$/, '') || '/';
  const detail = path.match(/^\/(leads|workflow)\/([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})(\/decision|\/timeline|\/activity|\/what-if)?$/i);
  if (detail) {
    const workflow = detail[1] === 'workflow';
    const tab = detail[3] === '/decision' ? 'Decision' :
      leadTabs.find(item => tabs[item] === detail[3]) ?? (workflow ? 'Workflow timeline' : 'Decision');
    return {view: (workflow ? 'Workflow explorer' : 'Lead CRM') as View, leadId: detail[2], tab, notFound: false};
  }
  const view = (Object.keys(pages) as View[]).find(item => pages[item] === path);
  return {view: view ?? 'Overview', leadId: undefined, tab: 'Decision' as LeadTab, notFound: !view};
}

export function useNavigation() {
  const [current, setCurrent] = useState(locationState);
  useEffect(() => {
    const update = () => setCurrent(locationState());
    window.addEventListener('popstate', update);
    return () => window.removeEventListener('popstate', update);
  }, []);
  function navigate(path: string, scroll = true) {
    if (window.location.pathname === path) return;
    window.history.pushState(null, '', path);
    setCurrent(locationState());
    if (scroll) window.scrollTo(0, 0);
  }
  return {...current, navigate};
}
