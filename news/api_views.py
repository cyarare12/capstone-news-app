"""
REST API views for third-party clients.

Authenticate with a token (``POST /api/token/``), HTTP Basic auth or the
browser session. Responses are JSON by default; send
``Accept: application/xml`` or add ``?format=xml`` for XML.
"""

from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import (
    SAFE_METHODS,
    BasePermission,
    IsAuthenticated,
)
from rest_framework.response import Response
from rest_framework.views import APIView

from .access import (
    can_delete_article,
    can_edit_article,
    can_view_article,
)
from .feeds import subscribed_articles, subscribed_newsletters
from .models import Article, CustomUser, Publisher
from .serializers import (
    ArticleSerializer,
    JournalistSerializer,
    NewsletterSerializer,
    PublisherSerializer,
)


class IsReader(BasePermission):
    """Allow only users whose role is reader."""

    message = 'Only readers have subscriptions.'

    def has_permission(self, request, view):
        """Return True for authenticated readers."""
        return bool(
            request.user.is_authenticated and request.user.role == 'reader'
        )


class CanWriteOrRead(IsAuthenticated):
    """
    Let any logged-in user read, but only journalists create.

    The view's ``add_permission`` names the group permission to check.
    """

    message = 'Only journalists can create this.'

    def has_permission(self, request, view):
        """Check the login, then the group permission for a POST."""
        if not super().has_permission(request, view):
            return False
        return request.method in SAFE_METHODS or request.user.has_perm(
            view.add_permission
        )


class ArticleListAPI(generics.ListCreateAPIView):
    """
    Return the client's subscribed articles, or submit a new one.

    GET returns approved articles from subscribed publishers and
    journalists. Non-readers have no subscriptions, so they get an empty
    list. POST lets a journalist submit an article, which then waits for an
    editor's approval like any other.
    """

    serializer_class = ArticleSerializer
    permission_classes = [CanWriteOrRead]
    add_permission = 'news.add_article'

    def get_queryset(self):
        """Return the reader's subscribed, approved articles."""
        user = self.request.user
        if user.role == 'reader':
            return subscribed_articles(user)
        return Article.objects.none()

    def perform_create(self, serializer):
        """Save the article as pending, written by the logged-in user."""
        serializer.save(author=self.request.user, approved=False)


class ArticleDetailAPI(generics.RetrieveUpdateDestroyAPIView):
    """
    Return, update or delete one article.

    Pending articles are only visible to their author and to editors.
    PUT, PATCH and DELETE follow the same rules as the website.
    """

    serializer_class = ArticleSerializer
    permission_classes = [IsAuthenticated]
    queryset = Article.objects.select_related('author', 'publisher')
    lookup_url_kwarg = 'article_id'

    def get_object(self):
        """Fetch the article and check the user may see it."""
        article = super().get_object()
        if not can_view_article(self.request.user, article):
            raise PermissionDenied('This article is not published yet.')
        return article

    def perform_update(self, serializer):
        """Save the changes if the user may edit this article."""
        if not can_edit_article(self.request.user, serializer.instance):
            raise PermissionDenied("You can't edit this article.")
        serializer.save()

    def perform_destroy(self, instance):
        """Delete the article if the user is allowed to."""
        if not can_delete_article(self.request.user, instance):
            raise PermissionDenied("You can't delete this article.")
        instance.delete()


class PublisherListAPI(generics.ListAPIView):
    """List all publishers."""

    serializer_class = PublisherSerializer
    permission_classes = [IsAuthenticated]
    queryset = Publisher.objects.prefetch_related(
        'editors', 'journalists'
    ).order_by('name')


class PublisherArticlesAPI(generics.ListAPIView):
    """List a publisher's approved articles."""

    serializer_class = ArticleSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        """Return the approved articles of the publisher in the URL."""
        publisher = get_object_or_404(
            Publisher, id=self.kwargs['publisher_id']
        )
        return (
            publisher.article_set.filter(approved=True)
            .select_related('author', 'publisher')
            .order_by('-published_date')
        )


class JournalistListAPI(generics.ListAPIView):
    """List all journalists."""

    serializer_class = JournalistSerializer
    permission_classes = [IsAuthenticated]
    queryset = CustomUser.objects.filter(role='journalist').order_by(
        'username'
    )


class JournalistArticlesAPI(generics.ListAPIView):
    """List a journalist's approved articles."""

    serializer_class = ArticleSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        """Return the approved articles of the journalist in the URL."""
        journalist = get_object_or_404(
            CustomUser, id=self.kwargs['user_id'], role='journalist'
        )
        return (
            journalist.articles.filter(approved=True)
            .select_related('author', 'publisher')
            .order_by('-published_date')
        )


class SubscribedNewslettersAPI(generics.ListCreateAPIView):
    """
    List newsletters from the reader's subscriptions, or publish one.

    POST is for journalists. The newsletter is emailed to subscribers.
    """

    serializer_class = NewsletterSerializer
    add_permission = 'news.add_newsletter'

    def get_permissions(self):
        """Readers may list newsletters; journalists may create them."""
        if self.request.method == 'POST':
            return [CanWriteOrRead()]
        return [IsReader()]

    def perform_create(self, serializer):
        """Save the newsletter, written by the logged-in user."""
        serializer.save(author=self.request.user)

    def get_queryset(self):
        """Return newsletters by subscribed publishers and journalists."""
        return subscribed_newsletters(self.request.user)


class SubscriptionAPI(APIView):
    """
    Subscribe (POST) or unsubscribe (DELETE) a reader.

    Works for both publishers and journalists. Only readers can subscribe.
    """

    permission_classes = [IsReader]

    def get_target(self):
        """Return the many-to-many manager and the object from the URL."""
        user = self.request.user
        if 'publisher_id' in self.kwargs:
            target = get_object_or_404(
                Publisher, id=self.kwargs['publisher_id']
            )
            return user.subscribed_publishers, target
        target = get_object_or_404(
            CustomUser, id=self.kwargs['user_id'], role='journalist'
        )
        return user.subscribed_journalists, target

    def post(self, request, **kwargs):
        """Subscribe the reader; returns 201 Created."""
        manager, target = self.get_target()
        manager.add(target)
        return Response(
            {'detail': f'Subscribed to {target}.'},
            status=status.HTTP_201_CREATED,
        )

    def delete(self, request, **kwargs):
        """Unsubscribe the reader; returns 204 No Content."""
        manager, target = self.get_target()
        manager.remove(target)
        return Response(status=status.HTTP_204_NO_CONTENT)
