"""Serializers that convert news models to and from JSON or XML."""

from django.db.models import Q
from rest_framework import serializers

from news.models import Article, CustomUser, Newsletter, Publisher


class PublisherChoiceMixin:
    """Check the publisher a client sends when it writes content."""

    def validate_publisher(self, publisher):
        """
        Accept only a publisher that the author writes for.

        Leaving it empty means independent work. The item's current
        publisher is always accepted, so an update can send it back.
        """
        if publisher is None:
            return None
        if self.instance is not None:
            author = self.instance.author
            current = Q(pk=self.instance.publisher_id)
        else:
            author = self.context['request'].user
            current = Q(pk=None)
        allowed = Publisher.objects.filter(
            Q(journalists=author) | current, pk=publisher.pk
        )
        if not allowed.exists():
            raise serializers.ValidationError(
                'The author does not write for this publisher.'
            )
        return publisher


class ArticleSerializer(PublisherChoiceMixin, serializers.ModelSerializer):
    """
    Serializer for Article model to convert to/from JSON or XML.

    Includes the author's username and the publisher's name so API
    clients don't need extra requests to show them.
    """

    author_username = serializers.CharField(
        source='author.username', read_only=True
    )
    publisher_name = serializers.CharField(
        source='publisher.name', read_only=True, default=None
    )

    class Meta:
        """Fields exposed for an article."""

        model = Article
        fields = [
            'id',
            'title',
            'content',
            'author',
            'author_username',
            'publisher',
            'publisher_name',
            'approved',
            'published_date',
        ]
        read_only_fields = ['author', 'approved', 'published_date']


class NewsletterSerializer(PublisherChoiceMixin, serializers.ModelSerializer):
    """Serializer for Newsletter model."""

    author_username = serializers.CharField(
        source='author.username', read_only=True
    )
    publisher_name = serializers.CharField(
        source='publisher.name', read_only=True, default=None
    )

    class Meta:
        """Fields exposed for a newsletter."""

        model = Newsletter
        fields = [
            'id',
            'title',
            'content',
            'author',
            'author_username',
            'publisher',
            'publisher_name',
            'published_date',
        ]
        read_only_fields = ['author', 'published_date']


class PublisherSerializer(serializers.ModelSerializer):
    """Serializer for Publisher model, with its staff's usernames."""

    editors = serializers.SlugRelatedField(
        many=True, read_only=True, slug_field='username'
    )
    journalists = serializers.SlugRelatedField(
        many=True, read_only=True, slug_field='username'
    )

    class Meta:
        """Fields exposed for a publisher."""

        model = Publisher
        fields = ['id', 'name', 'editors', 'journalists']


class JournalistSerializer(serializers.ModelSerializer):
    """Public details of a journalist (no email address)."""

    class Meta:
        """Fields exposed for a journalist."""

        model = CustomUser
        fields = ['id', 'username', 'first_name', 'last_name']
