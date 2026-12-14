from urllib.parse import urlencode

from django.contrib import admin
from django.db.models import Count, Q
from django.shortcuts import render
from django.urls import reverse

from accounts.models import ClaimToken, InviteToken, User
from families.models import (
    DeceasedMember,
    Family,
    FamilyCommitteeMember,
    FamilyMember,
    Relationship,
)
from news.models import Media, Post
from payments.models import DonationOption
from profiles.models import CommunityRole, Gallery


def _safe_reverse(name, query=None):
    try:
        url = reverse(name)
        if query:
            return f"{url}?{urlencode(query)}"
        return url
    except Exception:
        return "/admin/"


def build_directory_context():
    total_families = Family.objects.count()
    total_members = FamilyMember.objects.count()
    deceased_members = FamilyMember.objects.filter(is_deceased=True).count()
    living_members = max(total_members - deceased_members, 0)
    members_with_photos = FamilyMember.objects.exclude(photo="").exclude(photo__isnull=True).count()
    members_with_dob = FamilyMember.objects.filter(date_of_birth__isnull=False).count()
    members_with_anniversary = FamilyMember.objects.filter(wedding_anniversary__isnull=False).count()
    total_relationships = Relationship.objects.count()

    total_users = User.objects.count()
    linked_users = User.objects.filter(member__isnull=False).count()
    unused_invites = InviteToken.objects.filter(is_used=False).count()
    unused_claims = ClaimToken.objects.filter(is_claimed=False).count()

    committee_active = FamilyCommitteeMember.objects.filter(is_active=True).count()
    committee_linked = FamilyCommitteeMember.objects.filter(is_active=True, member__isnull=False).count()
    committee_unlinked = max(committee_active - committee_linked, 0)
    community_roles_active = CommunityRole.objects.filter(is_active=True).count()

    total_posts = Post.objects.count()
    auto_posts = Post.objects.filter(is_auto_generated=True).count()
    manual_posts = max(total_posts - auto_posts, 0)
    total_media = Media.objects.count()
    total_gallery = Gallery.objects.count()
    active_donations = DonationOption.objects.filter(is_active=True).count()
    deceased_archive_count = DeceasedMember.objects.count()

    # Branch breakdown
    raw_counts = (
        FamilyMember.objects.exclude(branch__isnull=True)
        .exclude(branch="")
        .values("branch")
        .annotate(total=Count("id"))
    )
    count_map = {row["branch"]: row["total"] for row in raw_counts}
    unassigned_count = FamilyMember.objects.filter(Q(branch__isnull=True) | Q(branch="")).count()

    branch_rows = []
    for branch_value, branch_label in FamilyMember.BRANCH_CHOICES:
        cnt = count_map.get(branch_value, 0)
        pct = round((cnt / total_members) * 100) if total_members else 0
        branch_rows.append(
            {
                "name": branch_label,
                "count": cnt,
                "pct": pct,
                "url": _safe_reverse("admin:families_familymember_changelist", {"branch__exact": branch_value}),
            }
        )
    if unassigned_count > 0:
        branch_rows.append(
            {
                "name": "Unassigned Branch",
                "count": unassigned_count,
                "pct": round((unassigned_count / total_members) * 100) if total_members else 0,
                "url": _safe_reverse("admin:families_familymember_changelist", {"branch__isnull": "True"}),
            }
        )

    photo_pct = round((members_with_photos / total_members) * 100) if total_members else 0
    dob_pct = round((members_with_dob / total_members) * 100) if total_members else 0

    # Actionable alerts for admins
    alerts = []
    if committee_unlinked > 0:
        alerts.append(
            {
                "level": "amber",
                "title": f"{committee_unlinked} active committee member(s) not linked to the Family Tree",
                "detail": "Link each committee record to its Family Tree Member so profile photos and contact info sync automatically.",
                "url": _safe_reverse("admin:families_familycommitteemember_changelist"),
                "cta": "Link Committee Records",
            }
        )
    if unassigned_count > 0:
        alerts.append(
            {
                "level": "blue",
                "title": f"{unassigned_count} member(s) have no Family Branch assigned",
                "detail": "Assigning a branch helps members appear under the right branch card on the interactive Family Tree.",
                "url": _safe_reverse("admin:families_familymember_changelist", {"branch__isnull": "True"}),
                "cta": "Review Unassigned Members",
            }
        )

    directory_sections = [
        {
            "group": "Family Directory",
            "title": "Members (Family Tree Profiles)",
            "count": total_members,
            "site_page": "/familytree",
            "description": "Every person shown in the interactive D3 Family Tree — name (English & Malayalam), branch, photo, DOB, wedding anniversary, contact details, and deceased status.",
            "list_url": _safe_reverse("admin:families_familymember_changelist"),
            "add_url": _safe_reverse("admin:families_familymember_add"),
        },
        {
            "group": "Family Directory",
            "title": "Families (Households & Branches)",
            "count": total_families,
            "site_page": "/familytree",
            "description": "Household/branch records grouping members with Member No, Serial No, address, and branch metadata.",
            "list_url": _safe_reverse("admin:families_family_changelist"),
            "add_url": _safe_reverse("admin:families_family_add"),
        },
        {
            "group": "Family Directory",
            "title": "Relationships (Tree Edges)",
            "count": total_relationships,
            "site_page": "/familytree",
            "description": "Directed PARENT, CHILD, SPOUSE, and SIBLING links that connect people into the visual tree.",
            "list_url": _safe_reverse("admin:families_relationship_changelist"),
            "add_url": _safe_reverse("admin:families_relationship_add"),
        },
        {
            "group": "Leadership & Roles",
            "title": "Committee (Records)",
            "count": committee_active,
            "site_page": "/committee",
            "description": "Office bearers and executive committee members per term (e.g. 2026-28). When linked to a Family Tree Member, their tree profile photo syncs automatically.",
            "list_url": _safe_reverse("admin:families_familycommitteemember_changelist"),
            "add_url": _safe_reverse("admin:families_familycommitteemember_add"),
        },
        {
            "group": "Leadership & Roles",
            "title": "Community Roles",
            "count": community_roles_active,
            "site_page": "/familytree & Permissions",
            "description": "Predefined role badges and global tree-manager permissions (enable 'Can manage all' to grant tree editing access across all branches).",
            "list_url": _safe_reverse("admin:profiles_communityrole_changelist"),
            "add_url": _safe_reverse("admin:profiles_communityrole_add"),
        },
        {
            "group": "News, Events & Media",
            "title": "News & Events (Posts)",
            "count": total_posts,
            "site_page": "/news-events & Home",
            "description": "Family announcements, upcoming events, Kudumbayogam highlights, and automated daily birthday/anniversary celebration posters. Attach photos inline.",
            "list_url": _safe_reverse("admin:news_post_changelist"),
            "add_url": _safe_reverse("admin:news_post_add"),
        },
        {
            "group": "News, Events & Media",
            "title": "Photo Gallery",
            "count": total_gallery,
            "site_page": "/gallery",
            "description": "Curated family photos and videos displayed on the public Gallery page.",
            "list_url": _safe_reverse("admin:profiles_gallery_changelist"),
            "add_url": _safe_reverse("admin:profiles_gallery_add"),
        },
        {
            "group": "Donations & Payments",
            "title": "Donation Options",
            "count": active_donations,
            "site_page": "/donate",
            "description": "UPI IDs, payee names, suggested amounts, and purposes displayed on the Contribute / Donate page.",
            "list_url": _safe_reverse("admin:payments_donationoption_changelist"),
            "add_url": _safe_reverse("admin:payments_donationoption_add"),
        },
        {
            "group": "Users & Access",
            "title": "Users, Invite Tokens & Claim Tokens",
            "count": total_users,
            "site_page": "/onboarding & /claim",
            "description": "Manage login accounts, generate Invite Tokens for new registrations, or issue Claim Tokens so a family member can claim an existing tree profile.",
            "list_url": _safe_reverse("admin:accounts_user_changelist"),
            "add_url": _safe_reverse("admin:accounts_claimtoken_add"),
        },
    ]

    admin_guides = [
        {
            "title": "1. Add a Member & Connect Them to the Tree",
            "steps": [
                "Open Family Directory → Members → Add Family Member.",
                "Fill Name, Gender, Branch, and Family under Identity & Family, and Date of Birth / Wedding Anniversary under Dates & Milestones.",
                "Upload a clear front-facing portrait under Tree Links & Media (OpenCV auto-centers faces for celebration posters).",
                "Select Parents in Tree Links & Media, or add a SPOUSE/PARENT link in Family Directory → Relationships.",
            ],
        },
        {
            "title": "2. Auto-Sync Committee Photos from the Family Tree",
            "steps": [
                "Open Leadership & Roles → Committee (Records) and click a committee member.",
                "In the Member field, search and select their matching Family Tree profile and click Save.",
                "Their Family Tree photo now appears automatically on /committee — any future photo update in the tree updates the Committee page too.",
            ],
        },
        {
            "title": "3. Automated Birthday, Wedding & Remembrance Posters",
            "steps": [
                "A scheduled job runs daily at 00:05 IST to scan Date of Birth, Wedding Anniversary, and Date of Death fields.",
                "For matches, Django automatically generates a 1080×1350 poster with smart face cropping and publishes it under News & Events (marked Auto-Generated).",
                "To prevent duplicate or unwanted posters for a date, edit or delete the generated Post in News & Events.",
            ],
        },
        {
            "title": "4. Publish Family News or Upcoming Events",
            "steps": [
                "Open News, Events & Media → News & Events → Add Post.",
                "Choose Post Type: 'News' for updates/reports, or 'Event' with a future Event Date & Location for upcoming events.",
                "Scroll to Post Media inline at the bottom of the same form to attach one or more photos, then click Save.",
            ],
        },
        {
            "title": "5. Invite Members or Let Them Claim Existing Profiles",
            "steps": [
                "If the person already exists on the Family Tree: go to Users & Access → Claim Tokens → Add Claim Token, select their Profile, set a username, and share the generated claim link.",
                "For brand-new invite-only signups: create an Invite Token under Users & Access → Invite Tokens.",
                "To reset any user's password: open Users & Access → Users and click 'Set password' beside their row.",
            ],
        },
        {
            "title": "6. Manage Donations & Global Tree Editors",
            "steps": [
                "To update UPI IDs or contribution presets on /donate, edit Donations & Payments → Donation Options.",
                "To let a trusted family coordinator edit any branch on the Family Tree without full Django Admin access, add them to a Community Role with 'Can manage all' checked.",
            ],
        },
    ]

    recent_posts = list(Post.objects.select_related("creator").order_by("-created_at")[:5])
    recent_members = list(FamilyMember.objects.select_related("family").order_by("-id")[:6])

    return {
        "stats": {
            "total_families": total_families,
            "total_members": total_members,
            "living_members": living_members,
            "deceased_members": deceased_members,
            "deceased_archive_count": deceased_archive_count,
            "members_with_photos": members_with_photos,
            "photo_pct": photo_pct,
            "members_with_dob": members_with_dob,
            "dob_pct": dob_pct,
            "members_with_anniversary": members_with_anniversary,
            "total_relationships": total_relationships,
            "total_users": total_users,
            "linked_users": linked_users,
            "unused_invites": unused_invites,
            "unused_claims": unused_claims,
            "committee_active": committee_active,
            "committee_linked": committee_linked,
            "committee_unlinked": committee_unlinked,
            "community_roles_active": community_roles_active,
            "total_posts": total_posts,
            "auto_posts": auto_posts,
            "manual_posts": manual_posts,
            "total_media": total_media,
            "total_gallery": total_gallery,
            "active_donations": active_donations,
        },
        "branch_rows": branch_rows,
        "alerts": alerts,
        "directory_sections": directory_sections,
        "admin_guides": admin_guides,
        "recent_posts": recent_posts,
        "recent_members": recent_members,
        "quick_links": {
            "directory_guide": _safe_reverse("admin_directory_guide"),
            "add_member": _safe_reverse("admin:families_familymember_add"),
            "members_list": _safe_reverse("admin:families_familymember_changelist"),
            "add_post": _safe_reverse("admin:news_post_add"),
            "committee_list": _safe_reverse("admin:families_familycommitteemember_changelist"),
            "add_claim": _safe_reverse("admin:accounts_claimtoken_add"),
            "donations_list": _safe_reverse("admin:payments_donationoption_changelist"),
        },
    }


def dashboard_callback(request, context):
    context.update(build_directory_context())
    return context


def admin_directory_guide_view(request):
    context = {
        **admin.site.each_context(request),
        "title": "Directory & Admin Guide",
        **build_directory_context(),
    }
    return render(request, "admin/directory_guide.html", context)
