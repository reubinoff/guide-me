from sqlmodel.ext.asyncio.session import AsyncSession

from service.db.places_dal import PlacesDAL
from service.db.tables.places import PlacesTable
from service.models.location import Coordinates, PlaceDetails


class TestPlacesDALAddNewPlace:
    """Tests for adding a single place."""

    async def test_add_new_place_success(self, places_dal: PlacesDAL, sample_place_details: PlaceDetails):
        result = await places_dal.add_new_place(sample_place_details)

        assert result is not None
        assert isinstance(result, PlacesTable)
        assert result.google_place_id == sample_place_details.place_id
        assert result.name == sample_place_details.name
        assert result.address == sample_place_details.address
        assert result.latitude == sample_place_details.coordinates.latitude
        assert result.longitude == sample_place_details.coordinates.longitude
        assert result.id is not None

    async def test_add_new_place_persists_to_database(
        self, db_session: AsyncSession, sample_place_details: PlaceDetails
    ):
        places_dal = PlacesDAL(db_session)
        result = await places_dal.add_new_place(sample_place_details)

        # Verify we can retrieve it by google_place_id
        retrieved = await places_dal.get_place_by_google_place_id(result.google_place_id)
        assert retrieved is not None
        assert retrieved.id == result.id
        assert retrieved.name == result.name


class TestPlacesDALGetPlaceByGooglePlaceId:
    """Tests for getting a place by Google Place ID."""

    async def test_get_existing_place(self, places_dal: PlacesDAL, sample_place_details: PlaceDetails):
        # Add a place first
        added = await places_dal.add_new_place(sample_place_details)

        # Retrieve it
        result = await places_dal.get_place_by_google_place_id(added.google_place_id)

        assert result is not None
        assert result.id == added.id
        assert result.google_place_id == added.google_place_id
        assert result.name == added.name

    async def test_get_nonexistent_place(self, places_dal: PlacesDAL):
        result = await places_dal.get_place_by_google_place_id("nonexistent_place_id")

        assert result is None


class TestPlacesDALGetPlaceById:
    """Tests for getting a place by internal ID."""

    async def test_get_existing_place_by_id(self, places_dal: PlacesDAL, sample_place_details: PlaceDetails):
        # Add a place first
        added = await places_dal.add_new_place(sample_place_details)

        # Retrieve it by ID
        result = await places_dal.get_place_by_id(added.id)

        assert result is not None
        assert result.id == added.id
        assert result.google_place_id == added.google_place_id
        assert result.name == added.name

    async def test_get_nonexistent_place_by_id(self, places_dal: PlacesDAL):
        result = await places_dal.get_place_by_id(999999)

        assert result is None


class TestPlacesDALGetPlacesByGooglePlaceIds:
    """Tests for getting multiple places by Google Place IDs."""

    async def test_get_multiple_existing_places(self, places_dal: PlacesDAL):
        # Create multiple place details
        places_to_add = [
            PlaceDetails(
                place_id=f"google_place_{i}",
                name=f"Place {i}",
                address=f"Address {i}",
                coordinates=Coordinates(latitude=48.0 + i * 0.01, longitude=16.0 + i * 0.01),
                category="restaurant",
                rating=4.5,
                user_ratings_total=100,
                distance_meters=500.0,
            )
            for i in range(3)
        ]

        # Add all places
        added_places = []
        for place in places_to_add:
            added = await places_dal.add_new_place(place)
            added_places.append(added)

        # Get all by google_place_ids
        google_place_ids = [p.google_place_id for p in added_places]
        results = await places_dal.get_places_by_google_place_ids(google_place_ids)

        assert len(results) == 3
        result_ids = {r.google_place_id for r in results}
        assert result_ids == set(google_place_ids)

    async def test_get_empty_list(self, places_dal: PlacesDAL):
        results = await places_dal.get_places_by_google_place_ids([])

        assert results == []

    async def test_get_mixed_existing_and_nonexistent(self, places_dal: PlacesDAL, sample_place_details: PlaceDetails):
        # Add one place
        added = await places_dal.add_new_place(sample_place_details)

        # Query with mix of existing and non-existing IDs
        mixed_ids = [added.google_place_id, "nonexistent_id_1", "nonexistent_id_2"]
        results = await places_dal.get_places_by_google_place_ids(mixed_ids)

        # Should only return the existing one
        assert len(results) == 1
        assert results[0].google_place_id == added.google_place_id


class TestPlacesDALFilterExistingPlaces:
    """Tests for filtering out existing places from a list of IDs."""

    async def test_filter_all_nonexistent(self, places_dal: PlacesDAL):
        nonexistent_ids = ["id1", "id2", "id3"]
        result = await places_dal.filter_existing_places(nonexistent_ids)

        # All IDs should be returned as they don't exist
        assert len(result) == 3
        assert set(result) == set(nonexistent_ids)

    async def test_filter_all_existing(self, places_dal: PlacesDAL):
        # Create some places
        places_to_add = [
            PlaceDetails(
                place_id=f"existing_{i}",
                name=f"Place {i}",
                address=f"Address {i}",
                coordinates=Coordinates(latitude=48.0, longitude=16.0),
                category="restaurant",
                rating=4.5,
                user_ratings_total=100,
                distance_meters=500.0,
            )
            for i in range(3)
        ]
        added_places = [await places_dal.add_new_place(p) for p in places_to_add]

        # Filter with all existing IDs
        existing_ids = [p.google_place_id for p in added_places]
        result = await places_dal.filter_existing_places(existing_ids)

        # Should return empty list as all exist
        assert result == []

    async def test_filter_mixed(self, places_dal: PlacesDAL, sample_place_details: PlaceDetails):
        # Add one place
        added = await places_dal.add_new_place(sample_place_details)

        # Mix of existing and non-existing
        mixed_ids = [added.google_place_id, "new_id_1", "new_id_2"]
        result = await places_dal.filter_existing_places(mixed_ids)

        # Should only return the non-existing IDs
        assert len(result) == 2
        assert set(result) == {"new_id_1", "new_id_2"}
        assert added.google_place_id not in result

    async def test_filter_empty_list(self, places_dal: PlacesDAL):
        result = await places_dal.filter_existing_places([])

        assert result == []


class TestPlacesDALAddNewPlacesBulk:
    """Tests for bulk adding places."""

    async def test_add_new_places_all_new(self, places_dal: PlacesDAL):
        # Create multiple place details
        places_to_add = [
            PlaceDetails(
                place_id=f"bulk_place_{i}",
                name=f"Bulk Place {i}",
                address=f"Bulk Address {i}",
                coordinates=Coordinates(latitude=48.0 + i * 0.01, longitude=16.0 + i * 0.01),
                category="restaurant",
                rating=4.5,
                user_ratings_total=100,
                distance_meters=500.0,
            )
            for i in range(5)
        ]

        # Add all places in bulk
        results = await places_dal.add_new_places_bulk(places_to_add)

        assert len(results) == 5
        result_ids = {r.google_place_id for r in results}
        expected_ids = {p.place_id for p in places_to_add}
        assert result_ids == expected_ids

        # Verify they're all persisted
        for place_detail in places_to_add:
            retrieved = await places_dal.get_place_by_google_place_id(place_detail.place_id)
            assert retrieved is not None
            assert retrieved.name == place_detail.name

    async def test_add_new_places_all_existing(self, places_dal: PlacesDAL):
        # First, add some places
        places_to_add = [
            PlaceDetails(
                place_id=f"existing_bulk_{i}",
                name=f"Existing Place {i}",
                address=f"Address {i}",
                coordinates=Coordinates(latitude=48.0, longitude=16.0),
                category="restaurant",
                rating=4.5,
                user_ratings_total=100,
                distance_meters=500.0,
            )
            for i in range(3)
        ]
        await places_dal.add_new_places_bulk(places_to_add)

        # Try to add the same places again
        results = await places_dal.add_new_places_bulk(places_to_add)

        # Should return empty list as all already exist
        assert results == []

    async def test_add_new_places_mixed(self, places_dal: PlacesDAL):
        # Add one place first
        existing_place = PlaceDetails(
            place_id="existing_place",
            name="Existing Place",
            address="Existing Address",
            coordinates=Coordinates(latitude=48.0, longitude=16.0),
            category="restaurant",
            rating=4.5,
            user_ratings_total=100,
            distance_meters=500.0,
        )
        await places_dal.add_new_place(existing_place)

        # Create list with mix of existing and new
        places_to_add = [
            existing_place,
            PlaceDetails(
                place_id="new_place_1",
                name="New Place 1",
                address="New Address 1",
                coordinates=Coordinates(latitude=48.1, longitude=16.1),
                category="cafe",
                rating=4.0,
                user_ratings_total=50,
                distance_meters=300.0,
            ),
            PlaceDetails(
                place_id="new_place_2",
                name="New Place 2",
                address="New Address 2",
                coordinates=Coordinates(latitude=48.2, longitude=16.2),
                category="bar",
                rating=4.2,
                user_ratings_total=75,
                distance_meters=400.0,
            ),
        ]

        results = await places_dal.add_new_places_bulk(places_to_add)

        # Should only add the 2 new places
        assert len(results) == 2
        result_ids = {r.google_place_id for r in results}
        assert result_ids == {"new_place_1", "new_place_2"}

    async def test_add_new_places_empty_list(self, places_dal: PlacesDAL):
        results = await places_dal.add_new_places_bulk([])

        assert results == []
