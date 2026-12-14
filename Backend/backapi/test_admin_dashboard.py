from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class AdminDashboardAndDirectoryTests(TestCase):
    def setUp(self):
        self.superuser = User.objects.create_superuser(
            username="admin_test_user",
            email="admin_test@example.com",
            password="StrongAdminPassword123!",
        )

    def test_directory_guide_requires_staff_login(self):
        response = self.client.get(reverse("admin_directory_guide"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response.url)

    def test_admin_dashboard_and_directory_guide_render_for_superuser(self):
        self.client.force_login(self.superuser)

        dash_res = self.client.get(reverse("admin:index"))
        self.assertEqual(dash_res.status_code, 200)
        self.assertContains(dash_res, "Admin Directory")
        self.assertContains(dash_res, "Family Branch Directory")

        guide_res = self.client.get(reverse("admin_directory_guide"))
        self.assertEqual(guide_res.status_code, 200)
        self.assertContains(guide_res, "Directory Information")
        self.assertContains(guide_res, "Step-by-Step Admin How-To Guides")

    def test_all_reorganized_admin_changelists_load(self):
        self.client.force_login(self.superuser)
        changelist_names = [
            "admin:accounts_user_changelist",
            "admin:accounts_invitetoken_changelist",
            "admin:accounts_claimtoken_changelist",
            "admin:families_family_changelist",
            "admin:families_familymember_changelist",
            "admin:families_relationship_changelist",
            "admin:families_deceasedmember_changelist",
            "admin:families_familycommitteemember_changelist",
            "admin:news_post_changelist",
            "admin:news_media_changelist",
            "admin:profiles_gallery_changelist",
            "admin:profiles_communityrole_changelist",
            "admin:payments_donationoption_changelist",
        ]
        for url_name in changelist_names:
            with self.subTest(url_name=url_name):
                res = self.client.get(reverse(url_name))
                self.assertEqual(res.status_code, 200)
