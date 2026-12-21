import { useTranslation } from 'react-i18next'
import { Page, PageHeader } from '@/components/layout/AppLayout'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/disclosure'
import { useAuth } from '@/contexts/AuthContext'
import Profile, { PreferencesPanel } from './Profile'
import Subscriptions from './Subscriptions'

export default function FarmerDashboard() {
  const { t } = useTranslation()
  const { user } = useAuth()
  return (
    <Page>
      <PageHeader
        title={t('dashboard.title', { name: user?.full_name ?? '' })}
        lede={t('dashboard.lede')}
      />
      <Tabs defaultValue="crops">
        <TabsList className="mb-6">
          <TabsTrigger value="crops">{t('dashboard.following')}</TabsTrigger>
          <TabsTrigger value="sms">{t('dashboard.prefsTitle')}</TabsTrigger>
          <TabsTrigger value="profile">{t('dashboard.profileTitle')}</TabsTrigger>
        </TabsList>
        <TabsContent value="crops">
          <Subscriptions />
        </TabsContent>
        <TabsContent value="sms" className="max-w-2xl">
          <PreferencesPanel />
        </TabsContent>
        <TabsContent value="profile" className="max-w-2xl">
          <Profile />
        </TabsContent>
      </Tabs>
    </Page>
  )
}
