#pragma once
#include "IConcurrentSet.hpp"
#include <cstdint>
#include <shared_mutex>
#include <vector>

class ConcurrentSkipList final : public IConcurrentSet {
    static constexpr int max_level_ = 32;
    struct Node {
        int key;
        std::vector<Node*> next;
        Node(int k, int levels) : key(k), next(static_cast<std::size_t>(levels), nullptr) {}
    };
    Node head_{0, max_level_};
    int levels_ = 1;
    std::size_t count_ = 0;
    std::uint64_t state_;
    mutable std::shared_mutex mutex_;
    std::uint64_t random_word();
    int random_level();
public:
    explicit ConcurrentSkipList(std::uint64_t seed = 1) : state_(seed) {}
    ~ConcurrentSkipList() override;
    bool contains(int key) const override;
    bool insert(int key) override;
    bool remove(int key) override;
    std::size_t size() const override;
    bool validate() const override;
};
