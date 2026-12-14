"""
Comprehensive tests for the accounts app.
Covers: User creation, login (success/fail/email/member_id), signup with tokens,
        Give Access flow, Claim Account flow, Go Independent flow, CSRF init.
"""
from django.test import TestCase
from django.contrib.auth import get_user_model
from families.models import Family, FamilyMember
from rest_framework.test import APIClient
import datetime
from .models import InviteToken, ClaimToken

User = get_user_model()


class UserCreationTests(TestCase):
    """Test user model creation and linking."""

    def setUp(self):
        self.family = Family.objects.create(sl_no="1", branch="Main", member_no="FAM-TEST-001")
        self.member = FamilyMember.objects.create(
            family=self.family, name="John Doe", age=30,
            relation="Head", date_of_birth=datetime.date(1994, 1, 1),
            blood_group="O+", occupation="Engineer"
        )

    def test_create_user_with_member(self):
        user = User.objects.create_user(username="john", email="john@example.com", password="Pass123!", member=self.member)
        self.assertEqual(user.username, "john")
        self.assertEqual(user.member, self.member)

    def test_create_user_without_member(self):
        user = User.objects.create_user(username="solo", email="solo@example.com", password="Pass123!")
        self.assertIsNone(user.member)

    def test_create_superuser(self):
        user = User.objects.create_superuser(username="admin", email="admin@example.com", password="Admin123!")
        self.assertTrue(user.is_superuser)
        self.assertTrue(user.is_staff)


class LoginTests(TestCase):
    """Test login endpoint with various identifiers."""

    def setUp(self):
        self.client = APIClient()
        self.family = Family.objects.create(sl_no="1", branch="Main", member_no="FAM-LOGIN-001")
        self.member = FamilyMember.objects.create(
            family=self.family, name="Login User", age=30,
            relation="Head", date_of_birth=datetime.date(1994, 1, 1)
        )
        self.user = User.objects.create_user(
            username="loginuser", email="login@example.com",
            password="ComplexPass123!", member=self.member
        )

    def test_login_with_username(self):
        res = self.client.post('/api/auth/login/', {"identifier": "loginuser", "password": "ComplexPass123!"}, format='json')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['username'], "loginuser")

    def test_login_with_email(self):
        res = self.client.post('/api/auth/login/', {"identifier": "login@example.com", "password": "ComplexPass123!"}, format='json')
        self.assertEqual(res.status_code, 200)

    def test_login_wrong_password(self):
        res = self.client.post('/api/auth/login/', {"identifier": "loginuser", "password": "wrong"}, format='json')
        self.assertEqual(res.status_code, 400)

    def test_login_nonexistent_user(self):
        res = self.client.post('/api/auth/login/', {"identifier": "nobody", "password": "any"}, format='json')
        self.assertEqual(res.status_code, 400)

    def test_login_missing_fields(self):
        res = self.client.post('/api/auth/login/', {"identifier": "loginuser"}, format='json')
        self.assertEqual(res.status_code, 400)


class SignupTests(TestCase):
    """Test signup with invite tokens."""

    def setUp(self):
        self.client = APIClient()
        self.family = Family.objects.create(sl_no="1", branch="Main", member_no="FAM-SIGNUP-001")
        self.member = FamilyMember.objects.create(
            family=self.family, name="New Person", age=20,
            relation="Son", date_of_birth=datetime.date(2004, 1, 1)
        )

    def test_signup_with_valid_token(self):
        token = InviteToken.objects.create(member=self.member)
        res = self.client.post('/api/auth/signup/', {
            "username": "newbie", "email": "newbie@example.com",
            "password": "ComplexPass123!", "invite_token": str(token.token)
        }, format='json')
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data['username'], "newbie")
        token.refresh_from_db()
        self.assertTrue(token.is_used)

    def test_signup_with_invalid_token(self):
        res = self.client.post('/api/auth/signup/', {
            "username": "bad", "email": "bad@example.com",
            "password": "ComplexPass123!", "invite_token": "not-a-real-uuid"
        }, format='json')
        self.assertEqual(res.status_code, 400)

    def test_signup_with_used_token(self):
        token = InviteToken.objects.create(member=self.member, is_used=True)
        res = self.client.post('/api/auth/signup/', {
            "username": "late", "email": "late@example.com",
            "password": "ComplexPass123!", "invite_token": str(token.token)
        }, format='json')
        self.assertEqual(res.status_code, 400)

    def test_signup_auto_login(self):
        """After signup, user should be logged in (session established)."""
        token = InviteToken.objects.create(member=None)
        res = self.client.post('/api/auth/signup/', {
            "username": "autouser", "email": "auto@example.com",
            "password": "ComplexPass123!", "invite_token": str(token.token)
        }, format='json')
        self.assertEqual(res.status_code, 201)
        # Should be able to hit /me/ immediately
        me_res = self.client.get('/api/auth/me/')
        self.assertEqual(me_res.status_code, 200)
        self.assertEqual(me_res.data['username'], "autouser")

    def test_signup_with_member_token_already_claimed_falls_back_to_generic(self):
        """Invite token tied to an already-account-linked member should still allow generic signup."""
        existing_user = User.objects.create_user(
            username="already_linked",
            email="already_linked@example.com",
            password="ComplexPass123!",
            member=self.member,
        )
        token = InviteToken.objects.create(member=self.member)

        res = self.client.post('/api/auth/signup/', {
            "username": "new_from_used_member_token",
            "email": "new_from_used_member_token@example.com",
            "password": "ComplexPass123!",
            "invite_token": str(token.token)
        }, format='json')

        self.assertEqual(res.status_code, 201)
        created = User.objects.get(username="new_from_used_member_token")
        self.assertIsNone(created.member)
        self.assertNotEqual(created.id, existing_user.id)


class GenerateInviteTokenTests(TestCase):
    """Test invite token generation permissions."""

    def setUp(self):
        self.client = APIClient()
        self.family = Family.objects.create(sl_no="1", branch="Main", member_no="FAM-INV-001")
        self.member = FamilyMember.objects.create(
            family=self.family, name="Invite Member", age=35, relation="Head"
        )
        self.member_user = User.objects.create_user(
            username="invite_member", email="invite_member@example.com", password="Pass123!", member=self.member
        )
        self.admin_user = User.objects.create_superuser(
            username="admin_no_member", email="admin_no_member@example.com", password="Admin123!"
        )
        self.regular_user_no_member = User.objects.create_user(
            username="plain_user", email="plain_user@example.com", password="Pass123!"
        )

    def test_member_user_can_generate_invite_token(self):
        self.client.force_authenticate(user=self.member_user)
        res = self.client.post('/api/auth/generate-invite-token/', format='json')
        self.assertEqual(res.status_code, 201)
        self.assertIn('token', res.data)
        token = InviteToken.objects.get(token=res.data['token'])
        self.assertEqual(token.member, self.member)

    def test_superuser_without_member_can_generate_invite_token(self):
        self.client.force_authenticate(user=self.admin_user)
        res = self.client.post('/api/auth/generate-invite-token/', format='json')
        self.assertEqual(res.status_code, 201)
        self.assertIn('token', res.data)
        token = InviteToken.objects.get(token=res.data['token'])
        self.assertIsNone(token.member)

    def test_regular_user_without_member_cannot_generate_invite_token(self):
        self.client.force_authenticate(user=self.regular_user_no_member)
        res = self.client.post('/api/auth/generate-invite-token/', format='json')
        self.assertEqual(res.status_code, 400)
        self.assertIn('error', res.data)


class MeAndLogoutTests(TestCase):
    """Test /me/ endpoint and logout."""

    def setUp(self):
        self.client = APIClient()
        self.family = Family.objects.create(sl_no="1", branch="Main", member_no="FAM-ME-001")
        self.member = FamilyMember.objects.create(
            family=self.family, name="Me User", age=30, relation="Head"
        )
        self.user = User.objects.create_user(
            username="meuser", email="me@example.com",
            password="Pass123!", member=self.member
        )

    def test_me_authenticated(self):
        self.client.force_authenticate(user=self.user)
        res = self.client.get('/api/auth/me/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['username'], "meuser")

    def test_me_unauthenticated(self):
        res = self.client.get('/api/auth/me/')
        self.assertIn(res.status_code, [401, 403])

    def test_logout(self):
        self.client.force_authenticate(user=self.user)
        res = self.client.post('/api/auth/logout/')
        self.assertEqual(res.status_code, 200)


class GiveAccessTests(TestCase):
    """Test the guardian Give Access flow."""

    def setUp(self):
        self.client = APIClient()
        self.family = Family.objects.create(sl_no="1", branch="Main", member_no="FAM-GA-001")
        # Guardian
        self.guardian_member = FamilyMember.objects.create(
            family=self.family, name="Guardian", age=40, relation="Head"
        )
        self.guardian = User.objects.create_user(
            username="guardian", email="guardian@example.com",
            password="Pass123!", member=self.guardian_member
        )
        # Managed member (no user account)
        self.managed = FamilyMember.objects.create(
            family=self.family, name="Child Member", age=10,
            relation="Son", created_by=self.guardian
        )

    def test_give_access_success(self):
        self.client.force_authenticate(user=self.guardian)
        res = self.client.post('/api/auth/give-access/', {
            "profile_id": self.managed.id,
            "username": "child_user",
            "password": "ChildPass123!"
        }, format='json')
        self.assertEqual(res.status_code, 201)
        self.assertIn("child_user", res.data['username'])
        # Verify user was created
        self.assertTrue(User.objects.filter(username="child_user").exists())

    def test_give_access_not_guardian(self):
        """Non-guardian cannot give access."""
        other_member = FamilyMember.objects.create(
            family=self.family, name="Other", age=30, relation="Brother"
        )
        other_user = User.objects.create_user(username="other", email="other@ex.com", password="Pass123!", member=other_member)
        self.client.force_authenticate(user=other_user)
        res = self.client.post('/api/auth/give-access/', {
            "profile_id": self.managed.id,
            "username": "hack", "password": "hack123!"
        }, format='json')
        self.assertEqual(res.status_code, 403)

    def test_give_access_already_has_account(self):
        """Cannot give access if profile already has an account."""
        User.objects.create_user(username="existing", email="ex@ex.com", password="Pass123!", member=self.managed)
        self.client.force_authenticate(user=self.guardian)
        res = self.client.post('/api/auth/give-access/', {
            "profile_id": self.managed.id,
            "username": "dup", "password": "dup123!"
        }, format='json')
        self.assertEqual(res.status_code, 400)

    def test_give_access_duplicate_username(self):
        """Cannot use an already-taken username."""
        self.client.force_authenticate(user=self.guardian)
        res = self.client.post('/api/auth/give-access/', {
            "profile_id": self.managed.id,
            "username": "guardian",  # Already exists
            "password": "Pass123!"
        }, format='json')
        self.assertEqual(res.status_code, 400)

    def test_give_access_missing_fields(self):
        self.client.force_authenticate(user=self.guardian)
        res = self.client.post('/api/auth/give-access/', {
            "profile_id": self.managed.id
        }, format='json')
        self.assertEqual(res.status_code, 400)

    def test_give_access_site_admin_on_imported_member(self):
        """Site admin can assign credentials to an imported member with no created_by."""
        imported = FamilyMember.objects.create(
            family=self.family, name="Imported Elder", age=70,
            relation="Head", email_id="elder@kollamparampil.com", created_by=None
        )
        admin_user = User.objects.create_superuser(username="siteadmin", email="sa@ex.com", password="AdminPass123!")
        self.client.force_authenticate(user=admin_user)

        ctx = self.client.get(f'/api/families/member-context/{imported.id}/')
        self.assertEqual(ctx.status_code, 200)
        self.assertTrue(ctx.data['allowed_actions']['can_give_credentials'])

        res = self.client.post('/api/auth/give-access/', {
            "profile_id": imported.id,
            "username": "elder_user",
            "password": "simple123",
        }, format='json')
        self.assertEqual(res.status_code, 201)
        created = User.objects.get(username="elder_user")
        self.assertEqual(created.email, "elder@kollamparampil.com")
        self.assertEqual(created.member_id, imported.id)

        # Verify member can log in immediately
        self.client.force_authenticate(user=None)
        login_res = self.client.post('/api/auth/login/', {"identifier": "elder_user", "password": "simple123"}, format='json')
        self.assertEqual(login_res.status_code, 200)

    def test_give_access_global_manager(self):
        """CommunityRole(can_manage_all=True) global manager can assign credentials."""
        from profiles.models import CommunityRole

        mgr_member = FamilyMember.objects.create(family=self.family, name="Global Mgr", age=45, relation="Head")
        mgr_user = User.objects.create_user(username="globalmgr", email="gm@ex.com", password="Pass123!", member=mgr_member)
        role = CommunityRole.objects.create(name="Tree Coordinator", can_manage_all=True, is_active=True)
        role.members.add(mgr_member)

        imported = FamilyMember.objects.create(family=self.family, name="Branch Cousin", age=30, relation="Other", created_by=None)
        self.client.force_authenticate(user=mgr_user)
        res = self.client.post('/api/auth/give-access/', {
            "profile_id": imported.id,
            "username": "cousin_login",
            "password": "pass1234",
        }, format='json')
        self.assertEqual(res.status_code, 201)
        self.assertTrue(User.objects.filter(username="cousin_login", member=imported).exists())

    def test_give_access_branch_manager(self):
        """Branch manager (parent in tree) can assign credentials to their child even if created_by is None."""
        child = FamilyMember.objects.create(family=self.family, name="Tree Child", age=18, relation="Son", created_by=None)
        child.parents.add(self.guardian_member)
        self.client.force_authenticate(user=self.guardian)

        res = self.client.post('/api/auth/give-access/', {
            "profile_id": child.id,
            "username": "tree_child_user",
            "password": "pass1234",
        }, format='json')
        self.assertEqual(res.status_code, 201)
        self.assertTrue(User.objects.filter(username="tree_child_user", member=child).exists())

    def test_give_access_duplicate_username_case_insensitive(self):
        self.client.force_authenticate(user=self.guardian)
        res = self.client.post('/api/auth/give-access/', {
            "profile_id": self.managed.id,
            "username": "GUARDIAN",
            "password": "pass1234",
        }, format='json')
        self.assertEqual(res.status_code, 400)

    def test_reset_member_credentials_permissions_and_flow(self):
        """Authorized manager can reset password; unauthorized user and non-superuser targeting superuser are blocked."""
        from profiles.models import CommunityRole

        target_user = User.objects.create_user(
            username="managed_login", email="m@ex.com", password="oldpass123", member=self.managed
        )
        # Guardian resets managed non-independent member's password
        self.client.force_authenticate(user=self.guardian)
        res = self.client.post('/api/auth/reset-member-credentials/', {
            "profile_id": self.managed.id,
            "password": "newpass123",
        }, format='json')
        self.assertEqual(res.status_code, 200)
        target_user.refresh_from_db()
        self.assertTrue(target_user.check_password("newpass123"))

        # After going independent, guardian can no longer reset
        self.managed.is_independent = True
        self.managed.save()
        res_ind = self.client.post('/api/auth/reset-member-credentials/', {
            "profile_id": self.managed.id,
            "password": "hacked123",
        }, format='json')
        self.assertEqual(res_ind.status_code, 403)

        # Global manager cannot reset a superuser's password
        su_member = FamilyMember.objects.create(family=self.family, name="Super Member", age=40, relation="Head")
        User.objects.create_superuser(username="topadmin", email="ta@ex.com", password="AdminPass123!", member=su_member)
        mgr_member = FamilyMember.objects.create(family=self.family, name="Mgr2", age=42, relation="Head")
        mgr_user = User.objects.create_user(username="mgr2", email="m2@ex.com", password="Pass123!", member=mgr_member)
        role = CommunityRole.objects.create(name="Global Editor", can_manage_all=True, is_active=True)
        role.members.add(mgr_member)

        self.client.force_authenticate(user=mgr_user)
        res_su = self.client.post('/api/auth/reset-member-credentials/', {
            "profile_id": su_member.id,
            "password": "hijack123",
        }, format='json')
        self.assertEqual(res_su.status_code, 403)


class GoIndependentTests(TestCase):
    """Test the Go Independent flow."""

    def setUp(self):
        self.client = APIClient()
        self.family = Family.objects.create(sl_no="1", branch="Main", member_no="FAM-IND-001")
        self.guardian_member = FamilyMember.objects.create(
            family=self.family, name="Guardian", age=40, relation="Head"
        )
        self.guardian = User.objects.create_user(
            username="guard2", email="guard2@example.com",
            password="Pass123!", member=self.guardian_member
        )
        self.managed = FamilyMember.objects.create(
            family=self.family, name="Dependent", age=20,
            relation="Son", created_by=self.guardian, is_independent=False
        )
        self.dependent_user = User.objects.create_user(
            username="dependent", email="dep@example.com",
            password="Pass123!", member=self.managed
        )

    def test_go_independent(self):
        self.client.force_authenticate(user=self.dependent_user)
        res = self.client.post('/api/auth/go-independent/')
        self.assertEqual(res.status_code, 200)
        self.managed.refresh_from_db()
        self.assertTrue(self.managed.is_independent)

    def test_already_independent(self):
        self.managed.is_independent = True
        self.managed.save()
        self.client.force_authenticate(user=self.dependent_user)
        res = self.client.post('/api/auth/go-independent/')
        self.assertEqual(res.status_code, 200)

    def test_go_independent_blocks_guardian_edit(self):
        """After going independent, guardian should not be able to edit."""
        self.managed.is_independent = True
        self.managed.save()
        self.client.force_authenticate(user=self.guardian)
        res = self.client.put(f'/api/families/managed/{self.managed.id}/', {
            "first_name": "Hacked", "last_name": "Name"
        }, format='json')
        self.assertIn(res.status_code, [403, 404])


class CsrfTests(TestCase):
    """Test CSRF init endpoint."""

    def test_csrf_init(self):
        client = APIClient()
        res = client.get('/api/csrf/')
        self.assertEqual(res.status_code, 200)
        self.assertIn('csrfToken', res.data)
